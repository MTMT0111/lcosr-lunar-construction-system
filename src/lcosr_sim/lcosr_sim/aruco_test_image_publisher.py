#!/usr/bin/env python3

import os

import cv2
import numpy as np
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Image

from ament_index_python.packages import get_package_share_directory


class ArucoTestImagePublisher(Node):
    def __init__(self):
        super().__init__('aruco_test_image_publisher')

        default_image = os.path.join(
            get_package_share_directory('lcosr_sim'),
            'models',
            'aruco_board',
            'materials',
            'textures',
            'aruco_4.png',
        )
        self.declare_parameter('image_path', default_image)
        self.declare_parameter('topic', '/lcosr/test/aruco_image')
        self.declare_parameter('frame_id', 'test_camera')
        self.declare_parameter('publish_rate_hz', 2.0)

        self.image_path = self.get_parameter('image_path').value
        self.topic = self.get_parameter('topic').value
        self.frame_id = self.get_parameter('frame_id').value
        publish_rate_hz = float(self.get_parameter('publish_rate_hz').value)

        self.publisher = self.create_publisher(Image, self.topic, 10)
        self.image = self._load_image(self.image_path)
        self.timer = self.create_timer(1.0 / max(publish_rate_hz, 0.1), self._publish_image)

        self.get_logger().info(
            f'[SIM] Publishing ArUco test image {self.image_path} on {self.topic}'
        )

    def _load_image(self, path: str):
        image = cv2.imread(path, cv2.IMREAD_GRAYSCALE)
        if image is None:
            raise FileNotFoundError(f'Failed to load ArUco image: {path}')
        return image

    def _publish_image(self):
        msg = Image()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.header.frame_id = self.frame_id
        msg.height = int(self.image.shape[0])
        msg.width = int(self.image.shape[1])
        msg.encoding = 'mono8'
        msg.is_bigendian = False
        msg.step = int(self.image.shape[1])
        msg.data = np.ascontiguousarray(self.image).tobytes()
        self.publisher.publish(msg)


def main(args=None):
    rclpy.init(args=args)
    node = ArucoTestImagePublisher()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
