#!/usr/bin/env python3

import json
from pathlib import Path
import sqlite3
from dataclasses import dataclass, field
from typing import List, Set

from ament_index_python.packages import get_package_share_directory
from lcosr_interfaces.msg import BlackboxEvent, QualityGateStatus
import rclpy
from rclpy.node import Node
from std_msgs.msg import String
import yaml


@dataclass
class ScenarioStage:
    name: str
    wait_sec: float = 0.0
    wait_for_reached: Set[str] = field(default_factory=set)
    wait_for_memory_count: int = 0
    wait_for_objects: Set[str] = field(default_factory=set)
    require_objects: Set[str] = field(default_factory=set)
    wait_for_quality_gates: Set[str] = field(default_factory=set)
    timeout_sec: float = 0.0


class ScenarioRunnerNode(Node):
    def __init__(self):
        super().__init__('scenario_runner_node')

        default_scenario = (
            get_package_share_directory('lcosr_mission')
            + '/config/demo_scenario.yaml'
        )
        default_memory_db = Path.home() / '.lcosr' / 'memory.db'

        self.declare_parameter('scenario_file', default_scenario)
        self.declare_parameter('auto_start', True)
        self.declare_parameter('start_delay_sec', 2.0)
        self.declare_parameter('task_status_topic', '/lcosr/task/status')
        self.declare_parameter('motion_status_topic', '/lcosr/motion/status')
        self.declare_parameter('quality_gate_topic', '/lcosr/quality_gate/status')
        self.declare_parameter('blackbox_topic', '/lcosr/blackbox/event')
        self.declare_parameter('memory_db_path', str(default_memory_db))
        self.declare_parameter('sqlite_busy_timeout_ms', 5000)

        scenario_file = str(self.get_parameter('scenario_file').value)
        self.auto_start = self._as_bool(self.get_parameter('auto_start').value)
        self.start_delay_sec = float(self.get_parameter('start_delay_sec').value)
        task_status_topic = str(self.get_parameter('task_status_topic').value)
        motion_status_topic = str(self.get_parameter('motion_status_topic').value)
        quality_gate_topic = str(self.get_parameter('quality_gate_topic').value)
        blackbox_topic = str(self.get_parameter('blackbox_topic').value)
        self.memory_db_path = Path(self.get_parameter('memory_db_path').value).expanduser()
        self.sqlite_busy_timeout_ms = int(
            self.get_parameter('sqlite_busy_timeout_ms').value
        )

        self.scenario: List[ScenarioStage] = self._load_scenario(scenario_file)
        self.start_time = self.get_clock().now()
        self.started = False
        self.completed = False
        self.current_stage_index = -1
        self.current_stage = None
        self.stage_started_time = None
        self.stage_reached = set()
        self.stage_wait_status = ''
        self.stage_memory_gate_announced = set()
        self.stage_quality_gate_announced = set()
        self.stage_quality_gate_failed_announced = set()
        self.stage_timeout_announced = False
        self.quality_gate_statuses = {}

        self.task_status_publisher = self.create_publisher(
            String, task_status_topic, 10
        )
        self.blackbox_publisher = self.create_publisher(
            BlackboxEvent, blackbox_topic, 10
        )
        self.create_subscription(
            String, motion_status_topic, self._on_motion_status, 10
        )
        self.create_subscription(
            QualityGateStatus,
            quality_gate_topic,
            self._on_quality_gate_status,
            10,
        )

        self.create_timer(0.2, self._tick)

        self.get_logger().info(
            f'[SCENARIO] Loaded {len(self.scenario)} stages from {scenario_file}'
        )
        if self.auto_start:
            self.get_logger().info(
                f'[SCENARIO] Auto-start enabled, delay={self.start_delay_sec:.1f}s'
            )
        else:
            self.get_logger().info('[SCENARIO] Auto-start disabled; runner is idle')

    def _as_bool(self, value) -> bool:
        if isinstance(value, bool):
            return value
        return str(value).strip().lower() in ('1', 'true', 'yes', 'on')

    def _load_scenario(self, path: str) -> List[ScenarioStage]:
        with open(path, 'r', encoding='utf-8') as stream:
            data = yaml.safe_load(stream) or {}

        stages = []
        for entry in data.get('stages', []):
            if not isinstance(entry, dict) or 'name' not in entry:
                continue
            stages.append(
                ScenarioStage(
                    name=str(entry['name']),
                    wait_sec=float(entry.get('wait_sec', 0.0) or 0.0),
                    wait_for_reached={
                        str(robot_id)
                        for robot_id in entry.get('wait_for_reached', []) or []
                    },
                    wait_for_memory_count=int(
                        entry.get('wait_for_memory_count', 0) or 0
                    ),
                    wait_for_objects={
                        str(object_id)
                        for object_id in entry.get('wait_for_objects', []) or []
                    },
                    require_objects={
                        str(object_id)
                        for object_id in entry.get('require_objects', []) or []
                    },
                    wait_for_quality_gates={
                        str(gate_name)
                        for gate_name in entry.get('wait_for_quality_gates', []) or []
                    },
                    timeout_sec=float(entry.get('timeout_sec', 0.0) or 0.0),
                )
            )
        return stages

    def _tick(self):
        if self.completed:
            return

        if not self.started:
            elapsed = (self.get_clock().now() - self.start_time).nanoseconds * 1e-9
            if self.auto_start and elapsed >= self.start_delay_sec:
                self._start_scenario()
            return

        if self.current_stage is None:
            return

        now = self.get_clock().now()
        elapsed = (now - self.stage_started_time).nanoseconds * 1e-9

        memory_ready = self._evaluate_memory_gates()
        if not memory_ready:
            if (
                self.current_stage.timeout_sec > 0.0
                and elapsed >= self.current_stage.timeout_sec
            ):
                if not self.stage_timeout_announced:
                    self._finish_stage('scenario_stage_timeout', 'warn')
                    self.stage_timeout_announced = True
            return

        quality_ready = self._evaluate_quality_gates()
        if not quality_ready:
            if (
                self.current_stage.timeout_sec > 0.0
                and elapsed >= self.current_stage.timeout_sec
            ):
                if not self.stage_timeout_announced:
                    self._finish_stage('scenario_stage_timeout', 'warn')
                    self.stage_timeout_announced = True
            return

        if self.current_stage.wait_for_reached:
            if self.current_stage.wait_for_reached.issubset(self.stage_reached):
                self._finish_stage('scenario_stage_complete', 'info')
                self._advance_stage()
                return

            if (
                self.current_stage.timeout_sec > 0.0
                and elapsed >= self.current_stage.timeout_sec
            ):
                self._finish_stage('scenario_stage_timeout', 'warn')
                self._advance_stage()
            return

        if elapsed >= self.current_stage.wait_sec:
            self._finish_stage('scenario_stage_complete', 'info')
            self._advance_stage()

    def _start_scenario(self):
        if self.started:
            return

        self.started = True
        self.get_logger().info('[SCENARIO] Starting deterministic demo scenario')
        self._publish_blackbox_event(
            event_type='scenario_started',
            severity='info',
            description='Mission scenario started',
        )
        self._advance_stage()

    def _advance_stage(self):
        self.current_stage_index += 1
        if self.current_stage_index >= len(self.scenario):
            self.current_stage = None
            self.completed = True
            self.get_logger().info('[SCENARIO] Scenario complete')
            self._publish_blackbox_event(
                event_type='scenario_complete',
                severity='info',
                description='Mission scenario complete',
            )
            return

        self.current_stage = self.scenario[self.current_stage_index]
        self.stage_started_time = self.get_clock().now()
        self.stage_reached = set()
        self.stage_wait_status = ''
        self.stage_memory_gate_announced = set()
        self.stage_quality_gate_announced = set()
        self.stage_quality_gate_failed_announced = set()
        self.stage_timeout_announced = False

        status_msg = String()
        status_msg.data = json.dumps({'state': self.current_stage.name})
        self.task_status_publisher.publish(status_msg)

        wait_note = ''
        if self.current_stage.wait_for_reached:
            wait_note = (
                f' waiting for {sorted(self.current_stage.wait_for_reached)}'
                f' timeout={self.current_stage.timeout_sec:.1f}s'
            )
        else:
            wait_note = f' fixed_wait={self.current_stage.wait_sec:.1f}s'

        stage_gate_note = self._stage_gate_note(self.current_stage)
        if stage_gate_note:
            wait_note = f'{wait_note}; {stage_gate_note}' if wait_note else stage_gate_note

        self.get_logger().info(
            f'[SCENARIO] Stage {self.current_stage_index + 1}/{len(self.scenario)} '
            f'-> {self.current_stage.name};{wait_note}'
        )
        self._publish_blackbox_event(
            event_type='task_stage',
            severity='info',
            description=f'Scenario published task stage {self.current_stage.name}',
        )

    def _finish_stage(self, event_type: str, severity: str):
        if self.current_stage is None:
            return

        elapsed = (
            self.get_clock().now() - self.stage_started_time
        ).nanoseconds * 1e-9

        if event_type == 'scenario_stage_timeout':
            description = self._timeout_description(elapsed)
            self.get_logger().warning(f'[SCENARIO] {description}')
        else:
            description = (
                f'Stage {self.current_stage.name} complete after {elapsed:.1f}s'
            )
            self.get_logger().info(f'[SCENARIO] {description}')

        self._publish_blackbox_event(
            event_type=event_type,
            severity=severity,
            description=description,
        )

    def _on_motion_status(self, msg: String):
        if not self.started or self.completed or self.current_stage is None:
            return

        if not self.current_stage.wait_for_reached:
            return

        try:
            payload = json.loads(msg.data)
        except json.JSONDecodeError:
            self.get_logger().warning(
                f'[SCENARIO] Could not parse motion status JSON: {msg.data}'
            )
            return

        if not isinstance(payload, dict):
            return

        robot_id = str(payload.get('robot_id', ''))
        status = str(payload.get('status', '')).upper()

        if status != 'REACHED':
            return

        if robot_id not in self.current_stage.wait_for_reached:
            return

        if robot_id in self.stage_reached:
            return

        self.stage_reached.add(robot_id)
        self.get_logger().info(
            f'[SCENARIO] Stage {self.current_stage.name} reached update: '
            f'{sorted(self.stage_reached)}/{sorted(self.current_stage.wait_for_reached)}'
        )

    def _on_quality_gate_status(self, msg: QualityGateStatus):
        self.quality_gate_statuses[msg.gate_name] = {
            'status': str(msg.status).strip().lower(),
            'measured_value': float(msg.measured_value),
            'required_threshold': float(msg.required_threshold),
            'failure_reason': str(msg.failure_reason),
        }

    def _stage_gate_note(self, stage: ScenarioStage) -> str:
        notes = []
        if stage.wait_for_memory_count > 0:
            notes.append(f'memory_count>={stage.wait_for_memory_count}')
        object_gates = sorted(stage.wait_for_objects | stage.require_objects)
        if object_gates:
            notes.append(f'objects={object_gates}')
        quality_gates = sorted(stage.wait_for_quality_gates)
        if quality_gates:
            notes.append(f'quality_gates={quality_gates}')
        return ', '.join(notes)

    def _evaluate_memory_gates(self) -> bool:
        if self.current_stage is None:
            return True

        stage = self.current_stage
        watched_objects = stage.wait_for_objects | stage.require_objects
        if stage.wait_for_memory_count <= 0 and not watched_objects:
            return True

        if not self.memory_db_path.exists():
            reason = f'memory db missing at {self.memory_db_path}'
            self._publish_waiting_status(reason)
            return False

        try:
            with self._open_memory_reader() as conn:
                cursor = conn.cursor()
                cursor.execute('SELECT name FROM sqlite_master WHERE type="table" AND name="objects"')
                if cursor.fetchone() is None:
                    reason = 'memory db exists but objects table is not ready'
                    self._publish_waiting_status(reason)
                    return False

                object_count = self._query_object_count(cursor)
                found_objects = self._query_existing_objects(cursor, watched_objects)
        except sqlite3.Error as exc:
            reason = f'memory db unavailable: {exc}'
            self._publish_waiting_status(reason)
            return False

        if stage.wait_for_memory_count > 0:
            if object_count < stage.wait_for_memory_count:
                reason = (
                    f'memory gate waiting for object count '
                    f'{object_count}/{stage.wait_for_memory_count}'
                )
                self._publish_waiting_status(reason)
                return False
            self._publish_memory_gate_pass_once(
                key=f'count:{stage.wait_for_memory_count}',
                description=(
                    f'EW-CMF object count {object_count} reached required '
                    f'{stage.wait_for_memory_count}'
                ),
            )

        missing_objects = sorted(watched_objects - found_objects)
        if missing_objects:
            reason = f'memory gate waiting for {", ".join(missing_objects)}'
            self._publish_waiting_status(reason)
            return False

        for object_id in sorted(watched_objects):
            self._publish_memory_gate_pass_once(
                key=f'object:{object_id}',
                description=f'{object_id} found in EW-CMF',
            )

        self.stage_wait_status = ''
        return True

    def _evaluate_quality_gates(self) -> bool:
        if self.current_stage is None:
            return True

        stage = self.current_stage
        if not stage.wait_for_quality_gates:
            return True

        for gate_name in sorted(stage.wait_for_quality_gates):
            gate_status = self.quality_gate_statuses.get(gate_name)
            if gate_status is None:
                self._publish_waiting_status(
                    f'quality gate waiting for {gate_name}',
                    event_type='quality_gate_waiting',
                )
                return False

            status = gate_status.get('status', '')
            if status == 'failed':
                self._publish_quality_gate_failed_once(gate_name, gate_status)
                return False

            if status != 'passed':
                self._publish_waiting_status(
                    f'quality gate waiting for {gate_name} status={status or "unknown"}',
                    event_type='quality_gate_waiting',
                )
                return False

            self._publish_quality_gate_pass_once(
                gate_name=gate_name,
                score=gate_status['measured_value'],
            )

        self.stage_wait_status = ''
        return True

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

    def _query_object_count(self, cursor) -> int:
        cursor.execute('SELECT COUNT(*) FROM objects')
        row = cursor.fetchone()
        return int(row[0]) if row else 0

    def _query_existing_objects(self, cursor, object_ids: Set[str]) -> Set[str]:
        if not object_ids:
            return set()

        placeholders = ','.join('?' for _ in object_ids)
        cursor.execute(
            f'SELECT id FROM objects WHERE id IN ({placeholders})',
            tuple(sorted(object_ids)),
        )
        return {str(row[0]) for row in cursor.fetchall()}

    def _publish_waiting_status(
        self,
        reason: str,
        event_type: str = 'memory_gate_waiting',
        severity: str = 'info',
    ):
        if reason == self.stage_wait_status:
            return

        self.stage_wait_status = reason
        if severity == 'warn':
            self.get_logger().warning(f'[SCENARIO] {reason}')
        else:
            self.get_logger().info(f'[SCENARIO] {reason}')
        self._publish_blackbox_event(
            event_type=event_type,
            severity=severity,
            description=reason,
        )

    def _publish_memory_gate_pass_once(self, key: str, description: str):
        if key in self.stage_memory_gate_announced:
            return

        self.stage_memory_gate_announced.add(key)
        self.get_logger().info(f'[SCENARIO] {description}')
        self._publish_blackbox_event(
            event_type='memory_gate_passed',
            severity='info',
            description=description,
        )

    def _publish_quality_gate_pass_once(self, gate_name: str, score: float):
        if gate_name in self.stage_quality_gate_announced:
            return

        self.stage_quality_gate_announced.add(gate_name)
        description = f'{gate_name} passed with score={score:.2f}'
        self.get_logger().info(f'[SCENARIO] {description}')
        self._publish_blackbox_event(
            event_type='quality_gate_passed',
            severity='info',
            description=description,
        )

    def _publish_quality_gate_failed_once(self, gate_name: str, gate_status: dict):
        failure_reason = gate_status.get('failure_reason', '') or 'no failure reason reported'
        measured = float(gate_status.get('measured_value', 0.0))
        threshold = float(gate_status.get('required_threshold', 0.0))
        description = (
            f'quality gate failed for {gate_name}: {failure_reason} '
            f'(score={measured:.2f}, threshold={threshold:.2f})'
        )
        self.stage_wait_status = description
        if gate_name in self.stage_quality_gate_failed_announced:
            return

        self.stage_quality_gate_failed_announced.add(gate_name)
        self.get_logger().warning(f'[SCENARIO] {description}')
        self._publish_blackbox_event(
            event_type='quality_gate_failed',
            severity='warn',
            description=description,
        )

    def _timeout_description(self, elapsed: float) -> str:
        stage = self.current_stage
        if stage is None:
            return 'Scenario stage timed out'

        if self.stage_wait_status:
            if 'memory gate waiting for ' in self.stage_wait_status:
                return (
                    f'memory gate timeout waiting for '
                    f'{self.stage_wait_status.split("memory gate waiting for ", 1)[1]}'
                )
            if 'quality gate failed for ' in self.stage_wait_status:
                return (
                    f'quality gate timeout after failed gate '
                    f'{self.stage_wait_status.split("quality gate failed for ", 1)[1]}'
                )
            if 'quality gate waiting for ' in self.stage_wait_status:
                return (
                    f'quality gate timeout waiting for '
                    f'{self.stage_wait_status.split("quality gate waiting for ", 1)[1]}'
                )
            if self.stage_wait_status.startswith('memory db'):
                return (
                    f'memory gate timeout waiting for '
                    f'{self.stage_wait_status}'
                )

        return (
            f'Stage {stage.name} timed out after {elapsed:.1f}s; '
            f'reached={sorted(self.stage_reached)} '
            f'expected={sorted(stage.wait_for_reached)}'
        )

    def _publish_blackbox_event(self, event_type: str, severity: str, description: str):
        now = self.get_clock().now()
        event = BlackboxEvent()
        event.event_type = event_type
        event.source = 'scenario_runner_node'
        event.severity = severity
        event.description = description
        event.mission_time_sec = (now - self.start_time).nanoseconds * 1e-9
        event.stamp = now.to_msg()
        self.blackbox_publisher.publish(event)


def main(args=None):
    rclpy.init(args=args)
    node = ScenarioRunnerNode()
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
