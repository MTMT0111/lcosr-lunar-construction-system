#!/usr/bin/env python3

import json
import math
from typing import Dict

import rclpy
from ament_index_python.packages import get_package_share_directory
from geometry_msgs.msg import PoseStamped
from rclpy.node import Node
from std_msgs.msg import String
import yaml

from lcosr_interfaces.msg import BlackboxEvent, RobotRole


class RoleGoalDispatcherNode(Node):
    def __init__(self):
        super().__init__('role_goal_dispatcher_node')

        default_rules = (
            get_package_share_directory('lcosr_multi_robot')
            + '/config/role_goal_rules.yaml'
        )
        self.declare_parameter('task_status_topic', '/lcosr/task/status')
        self.declare_parameter('role_topic', '/lcosr/role_assignment')
        self.declare_parameter('blackbox_topic', '/lcosr/blackbox/event')
        self.declare_parameter('goal_rules_file', default_rules)
        self.declare_parameter('goal_frame_id', 'world')

        task_status_topic = self.get_parameter('task_status_topic').value
        role_topic = self.get_parameter('role_topic').value
        blackbox_topic = self.get_parameter('blackbox_topic').value
        goal_rules_file = self.get_parameter('goal_rules_file').value
        self.goal_frame_id = str(self.get_parameter('goal_frame_id').value)

        self.goal_rules = self._load_goal_rules(goal_rules_file)
        self.current_roles: Dict[str, str] = {}
        self.last_task_state = None
        self.start_time = self.get_clock().now()

        self.goal_publishers = {
            'robot_a': self.create_publisher(
                PoseStamped, '/lcosr/robot_a/goal_pose', 10
            ),
            'robot_b': self.create_publisher(
                PoseStamped, '/lcosr/robot_b/goal_pose', 10
            ),
        }
        self.blackbox_publisher = self.create_publisher(
            BlackboxEvent, blackbox_topic, 10
        )

        self.create_subscription(
            String, task_status_topic, self._on_task_status, 10
        )
        self.create_subscription(
            RobotRole, role_topic, self._on_role_assignment, 10
        )

        self.get_logger().info(
            f'[GOAL_DISPATCH] Loaded {len(self.goal_rules)} task goal rules from '
            f'{goal_rules_file}'
        )

    def _load_goal_rules(self, path: str):
        with open(path, 'r', encoding='utf-8') as stream:
            data = yaml.safe_load(stream) or {}
        rules = {}
        for task_state, robot_map in data.items():
            rules[str(task_state)] = robot_map or {}
        return rules

    def _on_role_assignment(self, msg: RobotRole):
        self.current_roles[msg.robot_id] = msg.role

    def _on_task_status(self, msg: String):
        task_state = self._extract_task_state(msg.data)
        if not task_state:
            self.get_logger().warning(
                f'[GOAL_DISPATCH] Could not extract task state from: {msg.data}'
            )
            return

        if task_state == self.last_task_state:
            return

        if task_state not in self.goal_rules:
            self.get_logger().warning(
                f'[GOAL_DISPATCH] No goal rule for task_state={task_state}; skipping'
            )
            self.last_task_state = task_state
            return

        self.last_task_state = task_state
        for robot_id, goal_rule in self.goal_rules[task_state].items():
            if robot_id not in self.goal_publishers:
                self.get_logger().warning(
                    f'[GOAL_DISPATCH] No publisher configured for {robot_id}; skipping'
                )
                continue
            self._dispatch_goal(robot_id, task_state, goal_rule)

    def _extract_task_state(self, raw_status: str) -> str:
        stripped = raw_status.strip()
        if not stripped:
            return ''

        try:
            payload = json.loads(stripped)
        except json.JSONDecodeError:
            return stripped

        if isinstance(payload, dict):
            state = payload.get('state') or payload.get('task') or payload.get('name')
            if state:
                return str(state)
        return stripped

    def _dispatch_goal(self, robot_id: str, task_state: str, goal_rule: dict):
        now = self.get_clock().now()
        goal_name = str(goal_rule.get('goal_name', 'manual_goal'))
        role = str(goal_rule.get('role', self.current_roles.get(robot_id, 'Unknown')))
        x = float(goal_rule.get('x', 0.0))
        y = float(goal_rule.get('y', 0.0))
        yaw = float(goal_rule.get('yaw', 0.0))

        msg = PoseStamped()
        msg.header.stamp = now.to_msg()
        msg.header.frame_id = self.goal_frame_id
        msg.pose.position.x = x
        msg.pose.position.y = y
        msg.pose.position.z = 0.0
        msg.pose.orientation.z = math.sin(yaw * 0.5)
        msg.pose.orientation.w = math.cos(yaw * 0.5)

        self.goal_publishers[robot_id].publish(msg)
        self.get_logger().info(
            f'[GOAL_DISPATCH] {robot_id} ({role}) -> {goal_name} '
            f'for {task_state}: x={x:.2f}, y={y:.2f}, yaw={yaw:.2f}'
        )
        self._publish_blackbox_event(robot_id, goal_name, task_state, now)

    def _publish_blackbox_event(
        self, robot_id: str, goal_name: str, task_state: str, now
    ):
        event = BlackboxEvent()
        event.event_type = 'goal_dispatched'
        event.source = 'role_goal_dispatcher_node'
        event.severity = 'info'
        event.description = f'{robot_id} dispatched to {goal_name} for {task_state}'
        event.mission_time_sec = (now - self.start_time).nanoseconds * 1e-9
        event.stamp = now.to_msg()
        self.blackbox_publisher.publish(event)


def main(args=None):
    rclpy.init(args=args)
    node = RoleGoalDispatcherNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
