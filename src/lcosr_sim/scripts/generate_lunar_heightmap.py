#!/usr/bin/env python3

from __future__ import annotations

import struct
import zlib
from pathlib import Path

import numpy as np

WORLD_SIZE_METERS = 20.0
IMAGE_SIZE = 129
HEIGHT_RANGE_METERS = 0.42
BASE_HEIGHT_METERS = -0.015
MAX_ABS_HEIGHT_METERS = 0.21
OUTPUT_PATH = (
    Path(__file__).resolve().parent.parent
    / 'materials'
    / 'textures'
    / 'lunar_heightmap.png'
)

CRATERS = [
    {'center': (-7.2, -5.8), 'radius': 1.15, 'depth': 0.16, 'rim': 0.055},
    {'center': (-7.0, 5.4), 'radius': 0.95, 'depth': 0.14, 'rim': 0.045},
    {'center': (7.0, -5.2), 'radius': 1.25, 'depth': 0.18, 'rim': 0.060},
    {'center': (6.5, 5.9), 'radius': 1.05, 'depth': 0.15, 'rim': 0.050},
    {'center': (-2.2, 7.6), 'radius': 0.85, 'depth': 0.12, 'rim': 0.040},
]

FLAT_PATCHES = [
    {'center': (0.0, 0.0), 'radius': 3.05, 'target': -0.012},
    {'center': (0.0, 0.0), 'radius': 0.95, 'target': -0.010},
    {'center': (0.5, -0.5), 'radius': 0.95, 'target': -0.010},
    {'center': (1.65, 0.0), 'radius': 2.25, 'target': -0.012},
    {'center': (3.0, -1.8), 'radius': 0.95, 'target': -0.014},
    {'center': (3.2, 1.8), 'radius': 1.00, 'target': -0.014},
]


def bilinear_resample(grid: np.ndarray, target_size: int) -> np.ndarray:
    coarse_size = grid.shape[0]
    src_axis = np.linspace(0.0, coarse_size - 1, coarse_size)
    dst_axis = np.linspace(0.0, coarse_size - 1, target_size)

    row_resampled = np.vstack([
        np.interp(dst_axis, src_axis, row) for row in grid
    ])
    return np.vstack([
        np.interp(dst_axis, src_axis, row_resampled[:, col])
        for col in range(row_resampled.shape[1])
    ]).T


def octave_noise(rng: np.random.Generator, coarse_size: int, weight: float) -> np.ndarray:
    coarse = rng.random((coarse_size, coarse_size), dtype=np.float64)
    coarse = coarse * 2.0 - 1.0
    return bilinear_resample(coarse, IMAGE_SIZE) * weight


def world_axes() -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    axis = np.linspace(-WORLD_SIZE_METERS / 2.0, WORLD_SIZE_METERS / 2.0, IMAGE_SIZE)
    xs, ys = np.meshgrid(axis, axis)
    return axis, axis, xs, ys


def apply_craters(height_m: np.ndarray, xs: np.ndarray, ys: np.ndarray) -> np.ndarray:
    for crater in CRATERS:
        cx, cy = crater['center']
        radius = crater['radius']
        depth = crater['depth']
        rim = crater['rim']
        distance = np.sqrt((xs - cx) ** 2 + (ys - cy) ** 2)
        normalized = distance / radius

        bowl_mask = normalized <= 1.0
        bowl_profile = np.zeros_like(height_m)
        bowl_profile[bowl_mask] = -depth * (1.0 - normalized[bowl_mask] ** 2) ** 2

        rim_profile = rim * np.exp(-((normalized - 1.05) / 0.18) ** 2)
        taper_mask = normalized <= 1.55
        height_m[taper_mask] += bowl_profile[taper_mask] + rim_profile[taper_mask]
    return height_m


def flatten_patch(
    height_m: np.ndarray,
    xs: np.ndarray,
    ys: np.ndarray,
    center: tuple[float, float],
    radius: float,
    target: float,
) -> np.ndarray:
    distance = np.sqrt((xs - center[0]) ** 2 + (ys - center[1]) ** 2)
    blend_radius = radius * 1.35
    inside = distance <= radius
    blend = (distance > radius) & (distance < blend_radius)

    height_m[inside] = target
    if np.any(blend):
        alpha = (distance[blend] - radius) / (blend_radius - radius)
        smooth = alpha * alpha * (3.0 - 2.0 * alpha)
        height_m[blend] = target * (1.0 - smooth) + height_m[blend] * smooth
    return height_m


def write_png(path: Path, image: np.ndarray) -> None:
    try:
        import cv2  # type: ignore
    except Exception:
        cv2 = None

    if cv2 is not None:
        if cv2.imwrite(str(path), image):
            return
        raise RuntimeError(f'cv2.imwrite failed for {path}')

    height, width = image.shape
    raw = b''.join(b'\x00' + image[row].tobytes() for row in range(height))

    def chunk(chunk_type: bytes, data: bytes) -> bytes:
        return (
            struct.pack('!I', len(data))
            + chunk_type
            + data
            + struct.pack('!I', zlib.crc32(chunk_type + data) & 0xFFFFFFFF)
        )

    png = b''.join([
        b'\x89PNG\r\n\x1a\n',
        chunk(b'IHDR', struct.pack('!IIBBBBB', width, height, 8, 0, 0, 0, 0)),
        chunk(b'IDAT', zlib.compress(raw, level=9)),
        chunk(b'IEND', b''),
    ])
    path.write_bytes(png)


def generate_heightmap() -> np.ndarray:
    rng = np.random.default_rng(42)
    _, _, xs, ys = world_axes()

    noise = (
        octave_noise(rng, 9, 0.50)
        + octave_noise(rng, 17, 0.26)
        + octave_noise(rng, 33, 0.12)
    )
    noise -= float(noise.mean())
    noise /= max(float(np.max(np.abs(noise))), 1e-6)

    gentle_ridge = 0.028 * np.sin(xs * 0.55) * np.cos(ys * 0.42)
    low_swell = 0.018 * np.cos(xs * 0.18 + ys * 0.13)
    height_m = BASE_HEIGHT_METERS + noise * 0.070 + gentle_ridge + low_swell
    height_m = apply_craters(height_m, xs, ys)

    for patch in FLAT_PATCHES:
        height_m = flatten_patch(
            height_m,
            xs,
            ys,
            patch['center'],
            patch['radius'],
            patch['target'],
        )

    height_m = np.clip(height_m, -MAX_ABS_HEIGHT_METERS, MAX_ABS_HEIGHT_METERS)
    normalized = (height_m + (HEIGHT_RANGE_METERS / 2.0)) / HEIGHT_RANGE_METERS
    normalized = np.clip(normalized, 0.0, 1.0)
    return np.rint(normalized * 255.0).astype(np.uint8)


def main() -> None:
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    image = generate_heightmap()
    write_png(OUTPUT_PATH, image)
    print(f'Wrote {OUTPUT_PATH}')
    print(f'Height range (pixels): min={int(image.min())} max={int(image.max())}')


if __name__ == '__main__':
    main()
