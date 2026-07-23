#!/usr/bin/env python3

import json
from pathlib import Path
import sqlite3

from ament_index_python.packages import get_package_share_directory
from lcosr_interfaces.msg import BlackboxEvent, QualityGateStatus
import rclpy
from rclpy.node import Node
from std_msgs.msg import String
import yaml


class InsertionQualityEvaluatorNode(Node):
    def __init__(self):
        super().__init__('insertion_quality_evaluator_node')

        default_rules = (
            get_package_share_directory('lcosr_quality_gate')
            + '/config/quality_rules.yaml'
        )
        self.declare_parameter('conductivity_topic', '/lcosr/conductivity/status')
        self.declare_parameter('quality_gate_topic', '/lcosr/quality_gate/status')
        self.declare_parameter('blackbox_topic', '/lcosr/blackbox/event')
        self.declare_parameter('quality_rules_file', default_rules)
        self.declare_parameter('memory_db_path', str(Path.home() / '.lcosr' / 'memory.db'))
        self.declare_parameter('sqlite_busy_timeout_ms', 5000)

        conductivity_topic = str(self.get_parameter('conductivity_topic').value)
        quality_gate_topic = str(self.get_parameter('quality_gate_topic').value)
        blackbox_topic = str(self.get_parameter('blackbox_topic').value)
        quality_rules_file = str(self.get_parameter('quality_rules_file').value)
        self.memory_db_path = Path(self.get_parameter('memory_db_path').value).expanduser()
        self.sqlite_busy_timeout_ms = int(
            self.get_parameter('sqlite_busy_timeout_ms').value
        )

        self.rules = self._load_rules(quality_rules_file)
        self.start_time = self.get_clock().now()
        self.last_signature = None

        self.quality_publisher = self.create_publisher(QualityGateStatus, quality_gate_topic, 10)
        self.blackbox_publisher = self.create_publisher(BlackboxEvent, blackbox_topic, 10)
        self.create_subscription(String, conductivity_topic, self._on_conductivity, 10)

        self.get_logger().info(
            '[IQE] Insertion quality evaluator ready '
            f'(rules={quality_rules_file}, memory_db={self.memory_db_path})'
        )

    def _load_rules(self, path: str):
        with open(path, 'r', encoding='utf-8') as stream:
            data = yaml.safe_load(stream) or {}
        return data.get('InsertionVerified', {})

    def _on_conductivity(self, msg: String):
        try:
            payload = json.loads(msg.data)
        except json.JSONDecodeError:
            self.get_logger().warning(f'[IQE] Invalid conductivity JSON: {msg.data}')
            return

        signature = json.dumps(payload, sort_keys=True)
        if signature == self.last_signature:
            return
        self.last_signature = signature

        result = self._evaluate(payload)
        self._publish_quality_status(result)
        self._publish_blackbox_event(
            event_type='quality_gate_passed' if result['passed'] else 'quality_gate_failed',
            description=result['reason'],
            severity='info' if result['passed'] else 'warn',
        )

    def _evaluate(self, payload: dict) -> dict:
        required_object_id = str(self.rules.get('required_object_id', 'connector_base'))
        max_resistance_ohm = float(self.rules.get('max_resistance_ohm', 0.5))
        min_contact_force_n = float(self.rules.get('min_contact_force_n', 1.0))
        max_contact_force_n = float(self.rules.get('max_contact_force_n', 10.0))
        pass_score = float(self.rules.get('pass_score', 0.95))
        fail_score = float(self.rules.get('fail_score', 0.2))

        connector_id = str(payload.get('connector_id', ''))
        continuity = self._as_bool(payload.get('continuity', False))
        resistance_ohm = float(payload.get('resistance_ohm', 999.0))
        contact_force_n = float(payload.get('contact_force_n', 0.0))

        failure_reasons = []
        object_exists = self._object_exists(required_object_id)
        if not object_exists:
            failure_reasons.append(f'{required_object_id} missing in EW-CMF')
        if connector_id != required_object_id:
            failure_reasons.append(f'expected {required_object_id}, got {connector_id}')
        if not continuity:
            failure_reasons.append('continuity=false')
        if resistance_ohm > max_resistance_ohm:
            failure_reasons.append(
                f'resistance {resistance_ohm:.2f} > {max_resistance_ohm:.2f}'
            )
        if contact_force_n < min_contact_force_n or contact_force_n > max_contact_force_n:
            failure_reasons.append(
                f'contact_force {contact_force_n:.2f} outside '
                f'[{min_contact_force_n:.2f}, {max_contact_force_n:.2f}]'
            )

        if not failure_reasons:
            return {
                'passed': True,
                'score': pass_score,
                'reason': f'{required_object_id} continuity verified',
                'required_threshold': pass_score,
            }

        return {
            'passed': False,
            'score': fail_score,
            'reason': 'conductivity evidence failed: ' + '; '.join(failure_reasons),
            'required_threshold': pass_score,
        }

    def _as_bool(self, value) -> bool:
        if isinstance(value, bool):
            return value
        return str(value).strip().lower() in ('1', 'true', 'yes', 'on')

    def _object_exists(self, object_id: str) -> bool:
        if not self.memory_db_path.exists():
            return False

        try:
            with self._open_memory_reader() as conn:
                cursor = conn.cursor()
                cursor.execute(
                    'SELECT name FROM sqlite_master WHERE type="table" AND name="objects"'
                )
                if cursor.fetchone() is None:
                    return False

                cursor.execute('SELECT 1 FROM objects WHERE id = ? LIMIT 1', (object_id,))
                return cursor.fetchone() is not None
        except sqlite3.Error as exc:
            self.get_logger().warning(f'[IQE] Memory DB unavailable: {exc}')
            return False

    def _open_memory_reader(self):
        db_uri = self.memory_db_path.resolve().as_uri() + '?mode=ro&cache=shared'
        conn = sqlite3.connect(
            db_uri,
            uri=True,
            timeout=self.sqlite_busy_timeout_ms / 1000.0,
        )
        conn.execute('PRAGMA query_only=ON')
        conn.execute(f'PRAGMA busy_timeout={self.sqlite_busy_timeout_ms}')
        return conn

    def _publish_quality_status(self, result: dict):
        msg = QualityGateStatus()
        msg.gate_name = 'InsertionVerified'
        msg.status = 'passed' if result['passed'] else 'failed'
        msg.task_id = 'conductivity_check'
        msg.required_threshold = float(result['required_threshold'])
        msg.measured_value = float(result['score'])
        msg.failure_reason = result['reason']
        msg.stamp = self.get_clock().now().to_msg()
        self.quality_publisher.publish(msg)
        self.get_logger().info(
            f'[IQE] Published InsertionVerified status={msg.status} '
            f'score={msg.measured_value:.2f}'
        )

    def _publish_blackbox_event(self, event_type: str, description: str, severity: str):
        event = BlackboxEvent()
        event.event_type = event_type
        event.source = 'insertion_quality_evaluator_node'
        event.severity = severity
        event.description = description
        now = self.get_clock().now()
        event.mission_time_sec = (now - self.start_time).nanoseconds * 1e-9
        event.stamp = now.to_msg()
        self.blackbox_publisher.publish(event)


def main(args=None):
    rclpy.init(args=args)
    node = InsertionQualityEvaluatorNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
