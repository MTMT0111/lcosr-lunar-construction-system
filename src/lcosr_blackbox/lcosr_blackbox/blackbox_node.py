#!/usr/bin/env python3
# LCOS-R Digital Black Box Node
# Subscribes to task status, quality gate status, and blackbox events.
# Outputs: mission_report.json and mission_events.csv

import csv
import json
import os
import datetime

import rclpy
from rclpy.node import Node
from std_msgs.msg import String
from lcosr_interfaces.msg import QualityGateStatus, BlackboxEvent, RobotRole


class BlackboxNode(Node):
    def __init__(self):
        super().__init__('blackbox_node')

        # Storage
        self.events = []
        self.task_states = []
        self.gate_statuses = {}
        self.role_assignments = []
        self.mission_active = True
        self.start_time = self.get_clock().now()
        self.started_at = self._now_str()

        default_report_dir = os.path.expanduser('~/.lcosr/reports')
        default_run_id = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
        self.declare_parameter('report_dir', default_report_dir)
        self.declare_parameter('run_id', default_run_id)
        self.declare_parameter('write_run_subdir', True)
        self.declare_parameter('write_legacy_files', True)

        self.output_dir = os.path.expanduser(str(self.get_parameter('report_dir').value))
        self.run_id = str(self.get_parameter('run_id').value).strip() or default_run_id
        self.write_run_subdir = self._as_bool(self.get_parameter('write_run_subdir').value)
        self.write_legacy_files = self._as_bool(self.get_parameter('write_legacy_files').value)
        self.run_output_dir = os.path.join(self.output_dir, self.run_id)

        os.makedirs(self.output_dir, exist_ok=True)
        if self.write_run_subdir:
            os.makedirs(self.run_output_dir, exist_ok=True)

        # Subscribers
        self.sub_task = self.create_subscription(
            String, '/lcosr/task/status', self._on_task_status, 10
        )
        self.sub_gate = self.create_subscription(
            QualityGateStatus, '/lcosr/quality_gate/status', self._on_gate_status, 10
        )
        self.sub_bbox = self.create_subscription(
            BlackboxEvent, '/lcosr/blackbox/event', self._on_blackbox_event, 10
        )
        self.sub_roles = self.create_subscription(
            RobotRole, '/lcosr/role_assignment', self._on_role_assignment, 10
        )

        # Timer: save reports every 10 seconds
        self.create_timer(10.0, self._save_reports)

        self.get_logger().info(
            f'[BBOX] Black Box node started. run_id={self.run_id}, '
            f'logging to {self.output_dir}'
        )

    def _as_bool(self, value) -> bool:
        if isinstance(value, bool):
            return value
        return str(value).strip().lower() in ('1', 'true', 'yes', 'on')

    def _on_task_status(self, msg: String):
        self.task_states.append({
            'timestamp': self._now_str(),
            'data': msg.data,
        })
        self.get_logger().debug(f'[BBOX] Task status: {msg.data}')

    def _on_gate_status(self, msg: QualityGateStatus):
        self.gate_statuses[msg.gate_name] = {
            'status': msg.status,
            'measured_value': msg.measured_value,
            'required_threshold': msg.required_threshold,
            'failure_reason': msg.failure_reason,
            'timestamp': self._now_str(),
        }
        self.get_logger().info(
            f'[BBOX] Quality Gate {msg.gate_name}: {msg.status} '
            f'(val={msg.measured_value:.2f}, thresh={msg.required_threshold:.2f})'
        )

    def _on_blackbox_event(self, msg: BlackboxEvent):
        entry = {
            'timestamp': self._now_str(),
            'event_type': msg.event_type,
            'source': msg.source,
            'severity': msg.severity,
            'description': msg.description,
            'mission_time_sec': msg.mission_time_sec,
        }
        self.events.append(entry)
        level = 'INFO' if msg.severity == 'info' else msg.severity.upper()
        self.get_logger().info(f'[BBOX] [{level}] {msg.source}: {msg.description}')

    def _on_role_assignment(self, msg: RobotRole):
        entry = {
            'timestamp': self._now_str(),
            'robot_id': msg.robot_id,
            'role': msg.role,
            'battery_level': msg.battery_level,
            'task_state': msg.task_state,
        }
        self.role_assignments.append(entry)
        self.get_logger().info(
            f'[BBOX] [ROLE] {msg.robot_id}: {msg.role} ({msg.task_state})'
        )

    def _save_reports(self):
        if self.gate_statuses.get('InsertionVerified', {}).get('status') == 'passed':
            if self.mission_active:
                self.get_logger().info('[BBOX] === MISSION COMPLETE ===')
            self.mission_active = False

        report = self._build_report()
        targets = []
        if self.write_legacy_files:
            targets.append(self.output_dir)
        if self.write_run_subdir:
            targets.append(self.run_output_dir)

        for output_dir in dict.fromkeys(targets):
            try:
                os.makedirs(output_dir, exist_ok=True)
                self._write_reports(output_dir, report)
            except OSError as exc:
                self.get_logger().error(
                    f'[BBOX] Failed to write reports to {output_dir}: {exc}'
                )

    def _build_report(self):
        generated_at = self._now_str()
        return {
            'mission': 'LCOS-R Mission Record',
            'generated_at': generated_at,
            'run_metadata': {
                'run_id': self.run_id,
                'report_dir': self.output_dir,
                'run_report_dir': self.run_output_dir if self.write_run_subdir else '',
                'started_at': self.started_at,
                'generated_at': generated_at,
                'mission_active': self.mission_active,
                'node_name': self.get_name(),
            },
            'total_events': len(self.events),
            'task_states': self.task_states[-20:] if self.task_states else [],
            'quality_gates': self.gate_statuses,
            'role_assignments': self.role_assignments[-50:],
            'recent_events': self.events[-50:],
        }

    def _write_reports(self, output_dir: str, report: dict):
        # Save mission_events.csv
        csv_path = os.path.join(output_dir, 'mission_events.csv')
        fieldnames = [
            'timestamp',
            'event_type',
            'source',
            'severity',
            'description',
            'mission_time_sec',
        ]
        with open(csv_path, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(self.events)
        self.get_logger().debug(
            f'[BBOX] Events CSV saved to {csv_path} ({len(self.events)} events)'
        )

        # Save mission_report.json
        json_path = os.path.join(output_dir, 'mission_report.json')
        with open(json_path, 'w', encoding='utf-8') as f:
            json.dump(report, f, indent=2, ensure_ascii=False)
        self.get_logger().debug(f'[BBOX] Report JSON saved to {json_path}')

    def _now_str(self):
        return datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')


def main(args=None):
    rclpy.init(args=args)
    node = BlackboxNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        node.get_logger().info('[BBOX] Shutting down...')
    finally:
        node._save_reports()
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
