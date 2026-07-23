#!/usr/bin/env python3

from typing import Dict

import cv2
import numpy as np
import rclpy
from rclpy.node import Node
import yaml

from ament_index_python.packages import get_package_share_directory
from geometry_msgs.msg import PoseStamped
from lcosr_interfaces.msg import ObjectEvidence
from sensor_msgs.msg import Image

try:
    from cv_bridge import CvBridge
except Exception:
    CvBridge = None


class ArucoDetectorNode(Node):
    def __init__(self):
        super().__init__('aruco_detector_node')

        default_mapping = (
            get_package_share_directory('lcosr_perception') + '/config/tag_mapping.yaml'
        )
        self.declare_parameter('image_topic', '/camera/image_raw')
        self.declare_parameter('evidence_topic', '/lcosr/perception/object_evidence')
        self.declare_parameter('debug_image_topic', '/lcosr/perception/debug_image')
        self.declare_parameter('tag_mapping_file', default_mapping)
        self.declare_parameter('source_robot', 'robot_a')
        self.declare_parameter('source_sensor', 'camera')
        self.declare_parameter('camera_frame_id', 'camera_link')
        self.declare_parameter('fixed_depth_m', 1.0)
        self.declare_parameter('nominal_image_width', 640.0)
        self.declare_parameter('nominal_image_height', 480.0)
        self.declare_parameter('meters_per_pixel_at_1m', 0.0015)
        self.declare_parameter('confidence_base', 0.85)
        self.declare_parameter('aruco_dictionary', 'DICT_4X4_50')

        self.image_topic = self.get_parameter('image_topic').value
        evidence_topic = self.get_parameter('evidence_topic').value
        debug_image_topic = self.get_parameter('debug_image_topic').value
        self.source_robot = self.get_parameter('source_robot').value
        self.source_sensor = self.get_parameter('source_sensor').value
        self.camera_frame_id = self.get_parameter('camera_frame_id').value
        self.fixed_depth_m = float(self.get_parameter('fixed_depth_m').value)
        self.nominal_width = float(self.get_parameter('nominal_image_width').value)
        self.nominal_height = float(self.get_parameter('nominal_image_height').value)
        self.meters_per_pixel_at_1m = float(
            self.get_parameter('meters_per_pixel_at_1m').value
        )
        self.confidence_base = float(self.get_parameter('confidence_base').value)

        mapping_file = self.get_parameter('tag_mapping_file').value
        self.tag_mapping = self._load_tag_mapping(mapping_file)
        self.dictionary = self._create_dictionary(
            self.get_parameter('aruco_dictionary').value
        )
        self.detector = self._create_detector(self.dictionary)
        self.bridge = CvBridge() if CvBridge is not None else None

        self.pub_evidence = self.create_publisher(ObjectEvidence, evidence_topic, 10)
        self.pub_debug_image = self.create_publisher(Image, debug_image_topic, 10)
        self.sub_image = self.create_subscription(
            Image, self.image_topic, self._on_image, 10
        )

        self.get_logger().info(
            f'[PERCEPTION] ArUco detector listening on {self.image_topic}, '
            f'publishing {evidence_topic}, debug={debug_image_topic}, '
            f'loaded {len(self.tag_mapping)} tag mappings'
        )
        if self.bridge is None:
            self.get_logger().warning(
                '[PERCEPTION] cv_bridge import failed; debug image publishing '
                'will use a bgr8 fallback converter'
            )

    def _load_tag_mapping(self, path: str) -> Dict[int, Dict[str, object]]:
        with open(path, 'r', encoding='utf-8') as stream:
            raw = yaml.safe_load(stream) or {}
        tags = raw.get('tags', {})
        mapping = {}
        for tag_id, item in tags.items():
            mapping[int(tag_id)] = {
                'object_id': str(item['object_id']),
                'object_type': str(item['object_type']),
                'affordances': [str(value) for value in item.get('affordances', [])],
            }
        return mapping

    def _create_dictionary(self, dictionary_name: str):
        dictionary_id = getattr(cv2.aruco, dictionary_name, cv2.aruco.DICT_4X4_50)
        if hasattr(cv2.aruco, 'getPredefinedDictionary'):
            return cv2.aruco.getPredefinedDictionary(dictionary_id)
        return cv2.aruco.Dictionary_get(dictionary_id)

    def _create_detector(self, dictionary):
        parameters = cv2.aruco.DetectorParameters()
        if hasattr(cv2.aruco, 'ArucoDetector'):
            return cv2.aruco.ArucoDetector(dictionary, parameters)
        return None

    def _on_image(self, msg: Image):
        image = self._image_to_cv2(msg)
        if image is None:
            return

        if len(image.shape) == 2:
            gray = image
            debug_image = cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)
        else:
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            debug_image = image.copy()
        corners, ids = self._detect_markers(gray)
        if ids is None:
            self._draw_no_tag(debug_image)
            self._publish_debug_image(debug_image, msg)
            return

        cv2.aruco.drawDetectedMarkers(debug_image, corners, ids)
        for marker_corners, marker_id_arr in zip(corners, ids):
            tag_id = int(marker_id_arr[0])
            if tag_id not in self.tag_mapping:
                self._draw_marker_label(
                    debug_image,
                    marker_corners,
                    tag_id=tag_id,
                    object_id='unmapped',
                    object_type='unknown',
                    confidence=0.0,
                )
                self.get_logger().debug(f'[PERCEPTION] Ignoring unmapped tag id={tag_id}')
                continue

            evidence = self._build_evidence(tag_id, marker_corners, msg)
            self.pub_evidence.publish(evidence)
            self._draw_marker_label(
                debug_image,
                marker_corners,
                tag_id=tag_id,
                object_id=evidence.object_id,
                object_type=evidence.object_type,
                confidence=evidence.confidence,
            )
            self.get_logger().info(
                f'[PERCEPTION] tag={tag_id} -> '
                f'{evidence.object_type}:{evidence.object_id} '
                f'conf={evidence.confidence:.2f}'
            )
        self._publish_debug_image(debug_image, msg)

    def _detect_markers(self, gray_image):
        if self.detector is not None:
            corners, ids, _ = self.detector.detectMarkers(gray_image)
            return corners, ids
        corners, ids, _ = cv2.aruco.detectMarkers(gray_image, self.dictionary)
        return corners, ids

    def _image_to_cv2(self, msg: Image):
        encoding = msg.encoding.lower()
        channels_by_encoding = {
            'bgr8': 3,
            'rgb8': 3,
            'bgra8': 4,
            'rgba8': 4,
            'mono8': 1,
        }
        channels = channels_by_encoding.get(encoding)
        if channels is None:
            self.get_logger().warning(
                f'[PERCEPTION] unsupported image encoding: {msg.encoding}'
            )
            return None

        row_width = msg.width * channels
        if msg.step < row_width:
            self.get_logger().warning(
                f'[PERCEPTION] invalid image step={msg.step} for width={msg.width}'
            )
            return None

        array = np.frombuffer(msg.data, dtype=np.uint8)
        try:
            rows = array.reshape((msg.height, msg.step))
        except ValueError as exc:
            self.get_logger().warning(f'[PERCEPTION] image reshape failed: {exc}')
            return None

        compact = rows[:, :row_width]
        if channels == 1:
            return compact.reshape((msg.height, msg.width))

        image = compact.reshape((msg.height, msg.width, channels))
        if encoding == 'rgb8':
            return cv2.cvtColor(image, cv2.COLOR_RGB2BGR)
        if encoding == 'bgra8':
            return cv2.cvtColor(image, cv2.COLOR_BGRA2BGR)
        if encoding == 'rgba8':
            return cv2.cvtColor(image, cv2.COLOR_RGBA2BGR)
        return image

    def _build_evidence(self, tag_id: int, marker_corners, image_msg: Image) -> ObjectEvidence:
        mapping = self.tag_mapping[tag_id]
        evidence = ObjectEvidence()
        evidence.object_id = mapping['object_id']
        evidence.object_type = mapping['object_type']
        evidence.source_robot = self.source_robot
        evidence.source_sensor = self.source_sensor
        evidence.confidence = self._estimate_confidence(marker_corners)
        evidence.pose = self._estimate_pose(marker_corners, image_msg)
        evidence.verified = False
        evidence.affordances = list(mapping.get('affordances', []))
        evidence.risk_level = self._risk_level_for_type(evidence.object_type)
        evidence.stamp = self.get_clock().now().to_msg()
        return evidence

    def _estimate_pose(self, marker_corners, image_msg: Image) -> PoseStamped:
        """Placeholder pose estimator; replace internals with calibrated PnP later."""
        points = marker_corners.reshape((4, 2))
        center_u = float(points[:, 0].mean())
        center_v = float(points[:, 1].mean())
        width = float(image_msg.width or self.nominal_width)
        height = float(image_msg.height or self.nominal_height)
        scale = self.fixed_depth_m * self.meters_per_pixel_at_1m

        pose = PoseStamped()
        pose.header.stamp = image_msg.header.stamp
        pose.header.frame_id = image_msg.header.frame_id or self.camera_frame_id
        pose.pose.position.x = (center_u - width * 0.5) * scale
        pose.pose.position.y = (center_v - height * 0.5) * scale
        pose.pose.position.z = self.fixed_depth_m
        pose.pose.orientation.w = 1.0
        return pose

    def _estimate_confidence(self, marker_corners) -> float:
        points = marker_corners.reshape((4, 2))
        area = abs(cv2.contourArea(points.astype('float32')))
        normalized = min(area / 5000.0, 1.0)
        confidence = max(self.confidence_base, 0.65 + 0.25 * normalized)
        return min(confidence, 0.95)

    def _risk_level_for_type(self, object_type: str) -> str:
        if object_type in {'connector', 'anchor'}:
            return 'medium'
        return 'low'

    def _draw_no_tag(self, image):
        cv2.putText(
            image,
            'No tag detected',
            (12, 32),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.8,
            (0, 0, 255),
            2,
            cv2.LINE_AA,
        )

    def _draw_marker_label(
        self,
        image,
        marker_corners,
        tag_id: int,
        object_id: str,
        object_type: str,
        confidence: float,
    ):
        points = marker_corners.reshape((4, 2)).astype(int)
        min_x = int(points[:, 0].min())
        min_y = int(points[:, 1].min())
        start_x = max(min_x, 8)
        start_y = max(min_y - 62, 22)
        lines = [
            f'tag_id: {tag_id}',
            f'object_id: {object_id}',
            f'type: {object_type}',
            f'conf: {confidence:.2f}',
        ]

        for index, text in enumerate(lines):
            y = start_y + index * 18
            cv2.putText(
                image,
                text,
                (start_x, y),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5,
                (0, 255, 255),
                2,
                cv2.LINE_AA,
            )

    def _publish_debug_image(self, image, source_msg: Image):
        if self.bridge is not None:
            debug_msg = self.bridge.cv2_to_imgmsg(image, encoding='bgr8')
        else:
            debug_msg = Image()
            debug_msg.height = image.shape[0]
            debug_msg.width = image.shape[1]
            debug_msg.encoding = 'bgr8'
            debug_msg.is_bigendian = False
            debug_msg.step = image.shape[1] * 3
            debug_msg.data = image.tobytes()

        debug_msg.header = source_msg.header
        self.pub_debug_image.publish(debug_msg)


def main(args=None):
    rclpy.init(args=args)
    node = ArucoDetectorNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
