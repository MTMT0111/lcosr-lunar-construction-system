#!/usr/bin/env python3
# LCOS-R Quality Gate Node
# Monitors and validates construction milestones.
# V1 implements: MapCertified, InsertionVerified
# Publishes QualityGateStatus and BlackboxEvent.

import json

import rclpy
from rclpy.node import Node
from lcosr_interfaces.msg import QualityGateStatus, BlackboxEvent


class QualityGateNode(Node):
    def __init__(self):
        super().__init__('quality_gate_node')
        self.declare_parameter('auto_simulate', True)
        self.auto_simulate = self._as_bool(self.get_parameter('auto_simulate').value)

        # Gate registry: {gate_name: {status, threshold, measured}}
        self.gates = {
            'MapCertified': {
                'status': 'inactive',
                'required_threshold': 80.0,   # 80% coverage
                'measured_value': 0.0,
                'failure_reason': '',
                'task_id': 'survey_001',
            },
            'InsertionVerified': {
                'status': 'inactive',
                'required_threshold': 0.8,    # 0.8 mm tolerance
                'measured_value': 0.0,
                'failure_reason': '',
                'task_id': 'insert_001',
            },
        }

        # Publishers
        self.pub_gate = self.create_publisher(
            QualityGateStatus, '/lcosr/quality_gate/status', 10
        )
        self.pub_blackbox = self.create_publisher(
            BlackboxEvent, '/lcosr/blackbox/event', 10
        )

        # Start time
        self.start_time = self.get_clock().now()

        if self.auto_simulate:
            self.create_timer(4.0, self._tick_map_certified)
            self.create_timer(7.0, self._tick_insertion_verified)
            self.get_logger().info('[QGATE] Quality Gate Node started in auto-sim mode')
        else:
            self.get_logger().info('[QGATE] Quality Gate Node started in manual mode')

        # Publish initial
        self._publish_all_gates()

    def _as_bool(self, value) -> bool:
        if isinstance(value, bool):
            return value
        return str(value).strip().lower() in ('1', 'true', 'yes', 'on')

    def _tick_map_certified(self):
        gate = self.gates['MapCertified']
        if gate['status'] == 'passed':
            return

        # Simulate: increase coverage over time, pass at 85%
        gate['measured_value'] = min(100.0, gate['measured_value'] + 15.0)
        self.get_logger().info(
            f'[QGATE] MapCertified coverage: {gate["measured_value"]:.1f}% '
            f'(threshold: {gate["required_threshold"]:.0f}%)'
        )

        if gate['measured_value'] >= gate['required_threshold']:
            gate['status'] = 'passed'
            self.get_logger().info('[QGATE] MapCertified: PASSED!')
            self._publish_event(
                'quality_gate_event',
                f'MapCertified PASSED (coverage={gate["measured_value"]:.1f}%)'
            )
        else:
            gate['status'] = 'pending'

        self._publish_gate('MapCertified')

    def _tick_insertion_verified(self):
        gate = self.gates['InsertionVerified']
        if gate['status'] == 'passed':
            return

        # Only evaluate after MapCertified passes
        if self.gates['MapCertified']['status'] != 'passed':
            return

        # Simulate insertion tolerance improvement
        gate['measured_value'] = max(0.1, gate['measured_value'] - 0.15)
        self.get_logger().info(
            f'[QGATE] InsertionVerified tolerance: {gate["measured_value"]:.2f}mm '
            f'(threshold: {gate["required_threshold"]:.2f}mm)'
        )

        if gate['measured_value'] <= gate['required_threshold']:
            gate['status'] = 'passed'
            self.get_logger().info('[QGATE] InsertionVerified: PASSED!')
            self._publish_event(
                'quality_gate_event',
                f'InsertionVerified PASSED (tolerance={gate["measured_value"]:.2f}mm)'
            )
        else:
            gate['status'] = 'pending'

        self._publish_gate('InsertionVerified')

    def _publish_gate(self, gate_name: str):
        g = self.gates[gate_name]
        msg = QualityGateStatus()
        msg.gate_name = gate_name
        msg.status = g['status']
        msg.task_id = g['task_id']
        msg.required_threshold = float(g['required_threshold'])
        msg.measured_value = float(g['measured_value'])
        msg.failure_reason = g['failure_reason']
        now = self.get_clock().now()
        msg.stamp = now.to_msg()
        self.pub_gate.publish(msg)

    def _publish_all_gates(self):
        for gate_name in self.gates:
            self._publish_gate(gate_name)

    def _publish_event(self, event_type, description):
        msg = BlackboxEvent()
        msg.event_type = event_type
        msg.source = 'quality_gate'
        msg.severity = 'info'
        msg.description = description
        now = self.get_clock().now()
        msg.mission_time_sec = (now - self.start_time).nanoseconds * 1e-9
        msg.stamp = now.to_msg()
        self.pub_blackbox.publish(msg)


def main(args=None):
    rclpy.init(args=args)
    node = QualityGateNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
