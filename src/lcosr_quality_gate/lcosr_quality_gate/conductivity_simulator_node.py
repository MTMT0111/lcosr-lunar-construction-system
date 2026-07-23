#!/usr/bin/env python3

import json

from lcosr_interfaces.msg import BlackboxEvent
import rclpy
from rclpy.node import Node
from std_msgs.msg import String


class ConductivitySimulatorNode(Node):
    def __init__(self):
        super().__init__('conductivity_simulator_node')

        self.declare_parameter('connector_id', 'connector_base')
        self.declare_parameter('continuity', True)
        self.declare_parameter('resistance_ohm', 0.18)
        self.declare_parameter('contact_force_n', 3.2)
        self.declare_parameter('publish_delay_sec', 1.0)
        self.declare_parameter('fail_mode', False)
        self.declare_parameter('task_status_topic', '/lcosr/task/status')
        self.declare_parameter('motion_status_topic', '/lcosr/motion/status')
        self.declare_parameter('conductivity_topic', '/lcosr/conductivity/status')
        self.declare_parameter('blackbox_topic', '/lcosr/blackbox/event')

        self.connector_id = str(self.get_parameter('connector_id').value)
        self.continuity = self._as_bool(self.get_parameter('continuity').value)
        self.resistance_ohm = float(self.get_parameter('resistance_ohm').value)
        self.contact_force_n = float(self.get_parameter('contact_force_n').value)
        self.publish_delay_sec = float(self.get_parameter('publish_delay_sec').value)
        self.fail_mode = self._as_bool(self.get_parameter('fail_mode').value)
        task_status_topic = str(self.get_parameter('task_status_topic').value)
        motion_status_topic = str(self.get_parameter('motion_status_topic').value)
        conductivity_topic = str(self.get_parameter('conductivity_topic').value)
        blackbox_topic = str(self.get_parameter('blackbox_topic').value)

        self.task_state = ''
        self.last_motion_status = {}
        self.stage_sequence = 0
        self.last_published_stage = 0
        self.pending_stage = None
        self.pending_trigger_time = None
        self.start_time = self.get_clock().now()

        self.publisher = self.create_publisher(String, conductivity_topic, 10)
        self.blackbox_publisher = self.create_publisher(BlackboxEvent, blackbox_topic, 10)
        self.create_subscription(String, task_status_topic, self._on_task_status, 10)
        self.create_subscription(String, motion_status_topic, self._on_motion_status, 10)
        self.create_timer(0.1, self._tick)

        self.get_logger().info(
            '[COND] Conductivity simulator ready '
            f'(delay={self.publish_delay_sec:.1f}s, fail_mode={self.fail_mode})'
        )

    def _as_bool(self, value) -> bool:
        if isinstance(value, bool):
            return value
        return str(value).strip().lower() in ('1', 'true', 'yes', 'on')

    def _on_task_status(self, msg: String):
        try:
            payload = json.loads(msg.data)
        except json.JSONDecodeError:
            self.get_logger().warning(f'[COND] Invalid task status JSON: {msg.data}')
            return

        state = str(payload.get('state', ''))
        if not state:
            return

        state_changed = state != self.task_state
        self.task_state = state

        if state == 'ConductivityCheck' and state_changed:
            self.stage_sequence += 1
            self.pending_stage = self.stage_sequence
            self.pending_trigger_time = self.get_clock().now()
            self.get_logger().info(
                f'[COND] ConductivityCheck entered; scheduling stage {self.pending_stage}'
            )
        elif state != 'ConductivityCheck':
            self.pending_stage = None
            self.pending_trigger_time = None

    def _on_motion_status(self, msg: String):
        try:
            payload = json.loads(msg.data)
        except json.JSONDecodeError:
            return

        robot_id = str(payload.get("robot_id", ''))
        status = str(payload.get("status", ''))
        if robot_id:
            self.last_motion_status[robot_id] = status

    def _tick(self):
        if self.pending_stage is None or self.pending_trigger_time is None:
            return

        if self.pending_stage <= self.last_published_stage:
            return

        elapsed = (
            self.get_clock().now() - self.pending_trigger_time
        ).nanoseconds * 1e-9
        if elapsed < self.publish_delay_sec:
            return

        payload = self._build_payload()
        msg = String()
        msg.data = json.dumps(payload)
        self.publisher.publish(msg)
        self.last_published_stage = self.pending_stage

        description = (
            f'{payload["connector_id"]} continuity={payload["continuity"]} '
            f'resistance={payload["resistance_ohm"]:.2f}'
        )
        self.get_logger().info(f'[COND] Published {description}')
        self._publish_blackbox_event(
            event_type='conductivity_checked',
            description=description,
        )

        self.pending_stage = None
        self.pending_trigger_time = None

    def _build_payload(self):
        continuity = self.continuity
        resistance_ohm = self.resistance_ohm
        contact_force_n = self.contact_force_n

        if self.fail_mode:
            continuity = False
            resistance_ohm = max(5.0, self.resistance_ohm)

        return {
            'connector_id': self.connector_id,
            'continuity': continuity,
            'resistance_ohm': resistance_ohm,
            'contact_force_n': contact_force_n,
            'source': 'simulated_conductivity',
            'motion_status': self.last_motion_status,
        }

    def _publish_blackbox_event(self, event_type: str, description: str):
        event = BlackboxEvent()
        event.event_type = event_type
        event.source = 'conductivity_simulator_node'
        event.severity = 'info'
        event.description = description
        now = self.get_clock().now()
        event.mission_time_sec = (now - self.start_time).nanoseconds * 1e-9
        event.stamp = now.to_msg()
        self.blackbox_publisher.publish(event)


def main(args=None):
    rclpy.init(args=args)
    node = ConductivitySimulatorNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
