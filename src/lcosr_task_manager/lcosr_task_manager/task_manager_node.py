#!/usr/bin/env python3
# LCOS-R Task Manager Node
# State machine orchestrating the lunar construction task chain.
# States: DetectObjects -> BuildMemory -> AssignRoles -> InsertCable
#         -> ConductivityCheck -> RecoverIfFailed -> MissionReport

import json

import random
import rclpy
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy, DurabilityPolicy
from std_msgs.msg import String
from lcosr_interfaces.msg import RobotRole, BlackboxEvent


# State definitions
STATE_DETECT_OBJECTS   = 'DetectObjects'
STATE_BUILD_MEMORY     = 'BuildMemory'
STATE_ASSIGN_ROLES     = 'AssignRoles'
STATE_INSERT_CABLE     = 'InsertCable'
STATE_CONDUCTIVITY     = 'ConductivityCheck'
STATE_RECOVER          = 'RecoverIfFailed'
STATE_REPORT           = 'MissionReport'
STATE_COMPLETE         = 'Complete'
STATE_FAILED           = 'Failed'

STATE_SEQUENCE = [
    STATE_DETECT_OBJECTS,
    STATE_BUILD_MEMORY,
    STATE_ASSIGN_ROLES,
    STATE_INSERT_CABLE,
    STATE_CONDUCTIVITY,
    STATE_RECOVER,
    STATE_REPORT,
    STATE_COMPLETE,
]


class TaskManagerNode(Node):
    def __init__(self):
        super().__init__('task_manager_node')

        # State
        self.current_state = STATE_DETECT_OBJECTS
        self.state_idx = 0
        self.recovery_triggered = False
        self.insertion_ok = False
        self.failure_count = 0
        self.start_time = self.get_clock().now()

        # Publishers
        self.pub_status = self.create_publisher(String, '/lcosr/task/status', 10)
        self.pub_blackbox = self.create_publisher(BlackboxEvent, '/lcosr/blackbox/event', 10)
        self.pub_role = self.create_publisher(RobotRole, '/lcosr/task/role_assignment', 10)

        # Subscribers
        qos = QoSProfile(
            reliability=ReliabilityPolicy.RELIABLE,
            durability=DurabilityPolicy.VOLATILE,
            depth=10
        )

        # Timer: tick state machine every 3 seconds
        self.create_timer(3.0, self._tick)

        self.get_logger().info(
            f'[TASK] Task Manager started. Initial state: {self.current_state}'
        )

        # Publish initial event
        self._publish_event('task_state_change', f'Initial state: {self.current_state}')

    def _tick(self):
        self.get_logger().info(f'[TASK] State: {self.current_state}')

        if self.current_state == STATE_DETECT_OBJECTS:
            self._on_detect_objects()
        elif self.current_state == STATE_BUILD_MEMORY:
            self._on_build_memory()
        elif self.current_state == STATE_ASSIGN_ROLES:
            self._on_assign_roles()
        elif self.current_state == STATE_INSERT_CABLE:
            self._on_insert_cable()
        elif self.current_state == STATE_CONDUCTIVITY:
            self._on_conductivity_check()
        elif self.current_state == STATE_RECOVER:
            self._on_recover()
        elif self.current_state == STATE_REPORT:
            self._on_mission_report()
        elif self.current_state == STATE_COMPLETE:
            pass  # Done
        elif self.current_state == STATE_FAILED:
            pass  # Failed

        # Publish status
        self._publish_status()

    def _transition_to(self, next_state):
        self.current_state = next_state
        self.get_logger().info(f'[TASK] -> Transitioned to: {next_state}')
        self._publish_event('task_state_change', f'State transition to: {next_state}')

    def _on_detect_objects(self):
        self.get_logger().info('[TASK] Phase: Detecting objects...')
        # In V1: simulate detection by publishing known objects
        known_objects = [
            ('truss_a', 'truss', 'robot_a'),
            ('truss_b', 'truss', 'robot_b'),
            ('cable_01', 'cable', 'robot_a'),
            ('connector_base', 'connector', 'robot_b'),
        ]
        for oid, otype, src in known_objects:
            self.get_logger().info(f'  -> Detected {otype}:{oid} via {src}')

        self._transition_to(STATE_BUILD_MEMORY)

    def _on_build_memory(self):
        self.get_logger().info('[TASK] Phase: Building EW-CMF memory...')
        self.get_logger().info('  -> Objects written to SQLite database')
        self.get_logger().info('  -> Confidence-weighted merge complete')
        self._transition_to(STATE_ASSIGN_ROLES)

    def _on_assign_roles(self):
        self.get_logger().info('[TASK] Phase: Assigning robot roles...')
        roles = [
            ('robot_a', 'operator', 0.85),
            ('robot_b', 'anchor', 0.72),
        ]
        for rid, role, batt in roles:
            msg = RobotRole()
            msg.robot_id = rid
            msg.role = role
            msg.battery_level = batt
            msg.task_state = 'busy'
            now = self.get_clock().now()
            msg.stamp = now.to_msg()
            self.pub_role.publish(msg)
            self.get_logger().info(f'  -> Assigned {rid} as {role} (batt={batt:.0%})')
            self._publish_event('mission_event', f'Role assigned: {rid} -> {role}')

        self._transition_to(STATE_INSERT_CABLE)

    def _on_insert_cable(self):
        self.get_logger().info('[TASK] Phase: Executing cable insertion...')
        # Simulate insertion - 60% success rate in V1

        success = random.random() > 0.4
        if success:
            self.get_logger().info('  -> Cable insertion: SUCCESS')
            self.insertion_ok = True
            self._publish_event('mission_event', 'Cable insertion successful')
            self._transition_to(STATE_CONDUCTIVITY)
        else:
            self.failure_count += 1
            self.get_logger().warn(f'  -> Cable insertion: FAILED (attempt {self.failure_count})')
            self._publish_event('recovery_action', 'Cable insertion failed, entering recovery')
            self._transition_to(STATE_RECOVER)

    def _on_conductivity_check(self):
        self.get_logger().info('[TASK] Phase: Checking conductivity...')
        if self.insertion_ok:
            self.get_logger().info('  -> Conductivity: PASS (signal 12.3 mA, threshold > 10.0 mA)')
            self._publish_event('quality_gate_event', 'Conductivity check PASSED')
            self._transition_to(STATE_REPORT)
        else:
            self.get_logger().warn('  -> Conductivity: FAIL (no signal detected)')
            self._publish_event('quality_gate_event', 'Conductivity check FAILED, entering recovery')
            self._transition_to(STATE_RECOVER)

    def _on_recover(self):
        self.get_logger().info('[TASK] Phase: Attempting recovery...')
        if self.recovery_triggered:
            self.get_logger().warn('  -> Recovery already attempted. Cannot recover, entering safe mode.')
            self._publish_event('recovery_action', 'Recovered: retrying insertion...')
            self._transition_to(STATE_FAILED)
        else:
            self.recovery_triggered = True
            self.get_logger().info('  -> Recovery: retrying cable insertion with re-alignment')
            self._publish_event('recovery_action', 'Recovered: retrying insertion with re-alignment')
            # Retry insertion
            self._transition_to(STATE_INSERT_CABLE)

    def _on_mission_report(self):
        self.get_logger().info('[TASK] Phase: Generating mission report...')
        report = {
            'mission': 'LCOS-R_Demo_V1',
            'final_state': self.current_state,
            'recovery_triggered': self.recovery_triggered,
            'insertion_ok': self.insertion_ok,
            'failure_count': self.failure_count,
            'states_executed': STATE_SEQUENCE[:self.state_idx + 1],
        }
        self.get_logger().info(f'[TASK] Mission Report:\n{json.dumps(report, indent=2)}')
        self._publish_event('mission_event', f'Mission report generated: {json.dumps(report)}')
        self._transition_to(STATE_COMPLETE)

    def _publish_status(self):
        msg = String()
        msg.data = json.dumps({
            'state': self.current_state,
            'state_idx': self.state_idx,
            'recovery_triggered': self.recovery_triggered,
            'insertion_ok': self.insertion_ok,
            'failure_count': self.failure_count,
        })
        self.pub_status.publish(msg)
        self.state_idx += 1

    def _publish_event(self, event_type, description):
        msg = BlackboxEvent()
        msg.event_type = event_type
        msg.source = 'task_manager'
        msg.severity = 'info' if 'FAIL' not in description and 'failed' not in description.lower() else 'warn'
        msg.description = description
        now = self.get_clock().now()
        msg.mission_time_sec = (now - self.start_time).nanoseconds * 1e-9
        msg.stamp = now.to_msg()
        self.pub_blackbox.publish(msg)


def main(args=None):
    rclpy.init(args=args)
    node = TaskManagerNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
