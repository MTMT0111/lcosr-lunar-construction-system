#!/usr/bin/env python3

import argparse
import sys
import time

import rclpy
from rclpy.node import Node
from geometry_msgs.msg import PoseStamped


GOAL_PRESETS = {
    'scout_pose': (0.8, 0.0),
    'anchor_pose': (1.0, -0.5),
    'operator_pose': (1.2, 0.2),
    'inspect_pose': (1.2, 0.5),
    'return_pose_a': (0.0, 0.0),
    'return_pose_b': (1.0, 0.0),
}


class GoalSequencePublisher(Node):
    def __init__(self, robot_id: str, goal_name: str):
        super().__init__('goal_sequence_publisher')
        self.robot_id = robot_id
        self.goal_name = goal_name
        self.topic = f'/lcosr/{robot_id}/goal_pose'
        self.publisher = self.create_publisher(PoseStamped, self.topic, 10)
        self.max_publish_count = 5
        self.goal = self._resolve_goal(robot_id, goal_name)

        self.get_logger().info(
            f'[MOTION] Publishing goal {goal_name} to {self.topic}: '
            f'({self.goal[0]:.2f}, {self.goal[1]:.2f})'
        )

    def _resolve_goal(self, robot_id: str, goal_name: str):
        if goal_name == 'return_pose':
            goal_key = 'return_pose_a' if robot_id == 'robot_a' else 'return_pose_b'
            return GOAL_PRESETS[goal_key]
        if goal_name not in GOAL_PRESETS:
            raise ValueError(f'Unknown goal preset: {goal_name}')
        return GOAL_PRESETS[goal_name]

    def publish_goal_sequence(self):
        for _ in range(self.max_publish_count):
            msg = PoseStamped()
            msg.header.stamp = self.get_clock().now().to_msg()
            msg.header.frame_id = self.goal_name
            msg.pose.position.x = float(self.goal[0])
            msg.pose.position.y = float(self.goal[1])
            msg.pose.orientation.w = 1.0
            self.publisher.publish(msg)
            rclpy.spin_once(self, timeout_sec=0.1)
            time.sleep(0.4)

        self.get_logger().info(
            f'[MOTION] Goal {self.goal_name} sent to {self.robot_id}'
        )


def main(args=None):
    parser = argparse.ArgumentParser(add_help=True)
    parser.add_argument('--robot', required=True, choices=['robot_a', 'robot_b'])
    parser.add_argument(
        '--goal',
        required=True,
        choices=[
            'scout_pose',
            'anchor_pose',
            'operator_pose',
            'inspect_pose',
            'return_pose',
            'return_pose_a',
            'return_pose_b',
        ],
    )
    parsed_args, ros_args = parser.parse_known_args(sys.argv[1:] if args is None else args)

    rclpy.init(args=ros_args)
    node = GoalSequencePublisher(parsed_args.robot, parsed_args.goal)
    try:
        node.publish_goal_sequence()
    except KeyboardInterrupt:
        pass
    finally:
        try:
            node.destroy_node()
        except Exception:
            pass
        if rclpy.ok():
            rclpy.shutdown()
