#!/usr/bin/env python3

import os

import cv2


def main():
    script_dir = os.path.dirname(os.path.abspath(__file__))
    textures_dir = os.path.join(
        os.path.dirname(script_dir),
        'models',
        'aruco_board',
        'materials',
        'textures',
    )
    os.makedirs(textures_dir, exist_ok=True)

    aruco = cv2.aruco
    dictionary = aruco.getPredefinedDictionary(aruco.DICT_4X4_50)

    marker_size_px = 600
    white_border_px = 120

    for tag_id in range(1, 6):
        marker = aruco.generateImageMarker(dictionary, tag_id, marker_size_px)
        canvas = cv2.copyMakeBorder(
            marker,
            white_border_px,
            white_border_px,
            white_border_px,
            white_border_px,
            cv2.BORDER_CONSTANT,
            value=255,
        )
        output_path = os.path.join(textures_dir, f'aruco_{tag_id}.png')
        cv2.imwrite(output_path, canvas)
        print(f'wrote {output_path}')


if __name__ == '__main__':
    main()
