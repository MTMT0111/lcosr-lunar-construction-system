#!/usr/bin/env python3

import json

import rclpy
from rclpy.node import Node
from std_msgs.msg import String
import yaml

from ament_index_python.packages import get_package_share_directory
from lcosr_interfaces.msg import BlackboxEvent, RobotRole


class RoleManagerNode(Node):
    def __init__(self):
        super().__init__('role_manager_node')

        default_rules = (
            get_package_share_directory('lcosr_multi_robot') + '/config/role_rules.yaml'
        )
        self.declare_parameter('task_status_topic', '/lcosr/task/status')
        self.declare_parameter('role_topic', '/lcosr/role_assignment')
        self.declare_parameter('blackbox_topic', '/lcosr/blackbox/event')
        self.declare_parameter('role_rules_file', default_rules)
        self.declare_parameter('default_role', 'Idle')
        self.declare_parameter('battery_level', 100.0)

        task_status_topic = self.get_parameter('task_status_topic').value
        role_topic = self.get_parameter('role_topic').value
        blackbox_topic = self.get_parameter('blackbox_topic').value
        rules_file = self.get_parameter('role_rules_file').value
        self.default_role = str(self.get_parameter('default_role').value)
        self.battery_level = float(self.get_parameter('battery_level').value)

        self.role_rules = self._load_rules(rules_file)
        self.last_task_name = None
        self.start_time = self.get_clock().now()

        self.pub_role = self.create_publisher(RobotRole, role_topic, 10)
        self.pub_blackbox = self.create_publisher(BlackboxEvent, blackbox_topic, 10)
        self.sub_task_status = self.create_subscription(
            String, task_status_topic, self._on_task_status, 10
        )

        self.get_logger().info(
            f'[ROLE] Listening on {task_status_topic}, publishing roles on {role_topic}, '
            f'loaded {len(self.role_rules)} task rules'
        )

    def _load_rules(self, path: str):
        with open(path, 'r', encoding='utf-8') as stream:
            data = yaml.safe_load(stream) or {}
        rules = {}
        for task_name, mapping in data.items():
            rules[str(task_name)] = {
                str(robot_id): str(role)
                for robot_id, role in (mapping or {}).items()
            }
        return rules

    def _on_task_status(self, msg: String):
        task_name = self._extract_task_name(msg.data)
        if not task_name:
            self.get_logger().warning(f'[ROLE] Could not extract task name from: {msg.data}')
            return

        if task_name == self.last_task_name:
            return

        self.last_task_name = task_name
        assignments = self._assignments_for_task(task_name)
        for robot_id in ('robot_a', 'robot_b'):
            role = assignments.get(robot_id, self.default_role)
            self._publish_role_assignment(robot_id, role, task_name)

    def _extract_task_name(self, raw_status: str) -> str:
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

    def _assignments_for_task(self, task_name: str):
        return self.role_rules.get(task_name, {})

    def _publish_role_assignment(self, robot_id: str, role: str, task_name: str):
        now = self.get_clock().now()

        role_msg = RobotRole()
        role_msg.robot_id = robot_id
        role_msg.role = role
        role_msg.battery_level = self.battery_level
        role_msg.task_state = 'idle' if role.lower() == 'idle' else 'active'
        role_msg.stamp = now.to_msg()
        self.pub_role.publish(role_msg)

        self.get_logger().info(
            f'[ROLE] {robot_id} assigned {role} for {task_name}'
        )
        self._publish_blackbox_event(robot_id, role, task_name, now)

    def _publish_blackbox_event(self, robot_id: str, role: str, task_name: str, now):
        event = BlackboxEvent()
        event.event_type = 'role_assigned'
        event.source = 'role_manager_node'
        event.severity = 'info'
        event.description = f'{robot_id} assigned {role} for {task_name}'
        event.mission_time_sec = (now - self.start_time).nanoseconds * 1e-9
        event.stamp = now.to_msg()
        self.pub_blackbox.publish(event)


def main(args=None):
    rclpy.init(args=args)
    node = RoleManagerNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
