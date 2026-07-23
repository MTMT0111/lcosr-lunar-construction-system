#!/usr/bin/env python3

import argparse

from lcosr_interfaces.msg import QualityGateStatus
import rclpy
from rclpy.node import Node
from rclpy.utilities import remove_ros_args


class QualityTestPublisher(Node):
    def __init__(
        self,
        gate_name: str,
        passed: bool,
        score: float,
        reason: str,
        required_threshold: float,
    ):
        super().__init__('quality_test_publisher')
        self.publisher = self.create_publisher(
            QualityGateStatus,
            '/lcosr/quality_gate/status',
            10,
        )
        self.gate_name = gate_name
        self.passed = passed
        self.score = score
        self.reason = reason
        self.required_threshold = required_threshold
        self.publish_count = 0
        self.timer = self.create_timer(0.2, self._publish_once)

    def _publish_once(self):
        msg = QualityGateStatus()
        msg.gate_name = self.gate_name
        msg.status = 'passed' if self.passed else 'failed'
        msg.task_id = 'quality_test'
        msg.required_threshold = float(self.required_threshold)
        msg.measured_value = float(self.score)
        msg.failure_reason = '' if self.passed else self.reason
        msg.stamp = self.get_clock().now().to_msg()
        self.publisher.publish(msg)

        self.publish_count += 1
        self.get_logger().info(
            f'[QGATE_TEST] Published {msg.gate_name} status={msg.status} '
            f'score={msg.measured_value:.2f}'
        )
        if self.publish_count >= 5:
            self.timer.cancel()
            self.get_logger().info('[QGATE_TEST] Done')


def parse_args(args=None):
    parser = argparse.ArgumentParser(description='Publish a test QualityGateStatus')
    parser.add_argument('--gate', required=True, help='Quality gate name')
    parser.add_argument(
        '--passed',
        default='true',
        help='Whether the gate passed: true/false',
    )
    parser.add_argument(
        '--score',
        type=float,
        default=0.95,
        help='Measured gate score/value',
    )
    parser.add_argument(
        '--reason',
        default='test quality pass',
        help='Failure reason text when passed=false',
    )
    parser.add_argument(
        '--required-threshold',
        type=float,
        default=0.80,
        help='Required threshold stored in the status message',
    )
    return parser.parse_args(args=args)


def as_bool(value: str) -> bool:
    return str(value).strip().lower() in ('1', 'true', 'yes', 'on')


def main(args=None):
    cli_args = parse_args(remove_ros_args(args=args)[1:])
    rclpy.init(args=args)
    node = QualityTestPublisher(
        gate_name=cli_args.gate,
        passed=as_bool(cli_args.passed),
        score=cli_args.score,
        reason=cli_args.reason,
        required_threshold=cli_args.required_threshold,
    )
    try:
        while rclpy.ok() and node.publish_count < 5:
            rclpy.spin_once(node, timeout_sec=0.5)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
