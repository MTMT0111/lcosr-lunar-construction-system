#!/usr/bin/env python3

import json
import math
from dataclasses import dataclass
from typing import Optional

import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from geometry_msgs.msg import PoseStamped, Twist
from nav_msgs.msg import Odometry
from std_msgs.msg import String

from lcosr_interfaces.msg import BlackboxEvent


@dataclass
class RobotMotionState:
    robot_id: str
    odom_msg: Optional[Odometry] = None
    odom_received_time: Optional[rclpy.time.Time] = None
    goal_msg: Optional[PoseStamped] = None
    goal_name: str = 'manual_goal'
    goal_received_time: Optional[rclpy.time.Time] = None
    motion_started_time: Optional[rclpy.time.Time] = None
    reached_or_failed: bool = False
    active_goal_id: int = 0


class SimpleWaypointController(Node):
    def __init__(self):
        super().__init__('simple_waypoint_controller')

        self.declare_parameter('robots', ['robot_a', 'robot_b'])
        self.declare_parameter('goal_tolerance', 0.10)
        self.declare_parameter('yaw_tolerance', 0.20)
        self.declare_parameter('max_linear_speed', 0.20)
        self.declare_parameter('max_angular_speed', 0.60)
        self.declare_parameter('control_rate', 10.0)
        self.declare_parameter('odom_timeout_sec', 2.0)
        self.declare_parameter('motion_timeout_sec', 30.0)

        self.robot_ids = [
            str(robot_id) for robot_id in self.get_parameter('robots').value
        ]
        self.goal_tolerance = float(self.get_parameter('goal_tolerance').value)
        self.yaw_tolerance = float(self.get_parameter('yaw_tolerance').value)
        self.max_linear_speed = float(self.get_parameter('max_linear_speed').value)
        self.max_angular_speed = float(self.get_parameter('max_angular_speed').value)
        self.control_rate = float(self.get_parameter('control_rate').value)
        self.odom_timeout_sec = float(self.get_parameter('odom_timeout_sec').value)
        self.motion_timeout_sec = float(self.get_parameter('motion_timeout_sec').value)

        self.motion_states = {
            robot_id: RobotMotionState(robot_id=robot_id)
            for robot_id in self.robot_ids
        }
        self.cmd_publishers = {}
        self.mission_start_time = self.get_clock().now()

        self.status_publisher = self.create_publisher(
            String, '/lcosr/motion/status', 10
        )
        self.blackbox_publisher = self.create_publisher(
            BlackboxEvent, '/lcosr/blackbox/event', 10
        )

        for robot_id in self.robot_ids:
            self.cmd_publishers[robot_id] = self.create_publisher(
                Twist, f'/{robot_id}/cmd_vel', 10
            )
            self.create_subscription(
                Odometry,
                f'/{robot_id}/odom',
                self._make_odom_callback(robot_id),
                10,
            )
            self.create_subscription(
                PoseStamped,
                f'/lcosr/{robot_id}/goal_pose',
                self._make_goal_callback(robot_id),
                10,
            )

        self.create_timer(1.0 / max(self.control_rate, 0.1), self._control_loop)

        self.get_logger().info(
            f'[MOTION] Controller started for robots: {", ".join(self.robot_ids)}'
        )

    def _make_odom_callback(self, robot_id: str):
        def _callback(msg: Odometry):
            state = self.motion_states[robot_id]
            state.odom_msg = msg
            state.odom_received_time = self.get_clock().now()
        return _callback

    def _make_goal_callback(self, robot_id: str):
        def _callback(msg: PoseStamped):
            state = self.motion_states[robot_id]
            if self._is_duplicate_goal(state, msg):
                return
            state.goal_msg = msg
            state.goal_name = msg.header.frame_id or 'manual_goal'
            state.goal_received_time = self.get_clock().now()
            state.motion_started_time = self.get_clock().now()
            state.reached_or_failed = False
            state.active_goal_id += 1
            self.get_logger().info(
                f'[MOTION] {robot_id} received goal {state.goal_name}: '
                f'({msg.pose.position.x:.2f}, {msg.pose.position.y:.2f})'
            )
            self._publish_status(
                robot_id, 'STARTED', state.goal_name, distance_error=None
            )
            self._publish_blackbox_event(
                robot_id=robot_id,
                event_type='motion_started',
                result='started',
                goal_name=state.goal_name,
                description=(
                    f'SimpleWaypoint started for {robot_id} toward '
                    f'{state.goal_name} ({msg.pose.position.x:.2f}, {msg.pose.position.y:.2f})'
                ),
                severity='info',
            )
        return _callback

    def _is_duplicate_goal(self, state: RobotMotionState, msg: PoseStamped) -> bool:
        if state.goal_msg is None or state.reached_or_failed:
            return False

        same_name = (msg.header.frame_id or 'manual_goal') == state.goal_name
        same_x = abs(msg.pose.position.x - state.goal_msg.pose.position.x) < 1e-4
        same_y = abs(msg.pose.position.y - state.goal_msg.pose.position.y) < 1e-4

        return same_name and same_x and same_y

    def _control_loop(self):
        for robot_id, state in self.motion_states.items():
            if state.goal_msg is None:
                self._publish_zero_velocity(robot_id)
                continue

            if state.odom_msg is None:
                waited = (
                    self.get_clock().now() - state.goal_received_time
                ).nanoseconds * 1e-9
                if waited > self.odom_timeout_sec:
                    self._handle_motion_failure(
                        robot_id,
                        state,
                        'FAILED',
                        f'No odom received for {robot_id} within {waited:.2f}s',
                    )
                continue

            odom_age = (
                self.get_clock().now() - state.odom_received_time
            ).nanoseconds * 1e-9
            if odom_age > self.odom_timeout_sec:
                self._handle_motion_failure(
                    robot_id,
                    state,
                    'FAILED',
                    f'Odom timeout for {robot_id}: {odom_age:.2f}s',
                )
                continue

            elapsed = (
                self.get_clock().now() - state.motion_started_time
            ).nanoseconds * 1e-9
            if elapsed > self.motion_timeout_sec:
                self._handle_motion_failure(
                    robot_id,
                    state,
                    'FAILED',
                    f'Motion timeout for {robot_id} after {elapsed:.2f}s',
                )
                continue

            self._drive_toward_goal(robot_id, state)

    def _drive_toward_goal(self, robot_id: str, state: RobotMotionState):
        odom_pose = state.odom_msg.pose.pose
        goal_pose = state.goal_msg.pose

        current_x = odom_pose.position.x
        current_y = odom_pose.position.y
        goal_x = goal_pose.position.x
        goal_y = goal_pose.position.y

        dx = goal_x - current_x
        dy = goal_y - current_y
        distance = math.hypot(dx, dy)

        if distance < self.goal_tolerance:
            self._publish_zero_velocity(robot_id)
            self._publish_status(
                robot_id,
                'REACHED',
                state.goal_name,
                distance_error=distance,
            )
            self._publish_blackbox_event(
                robot_id=robot_id,
                event_type='motion_reached',
                result='reached',
                goal_name=state.goal_name,
                description=(
                    f'SimpleWaypoint reached for {robot_id} at {state.goal_name} '
                    f'with distance_error={distance:.3f}'
                ),
                severity='info',
            )
            self.get_logger().info(
                f'[MOTION] {robot_id} reached {state.goal_name} '
                f'(distance_error={distance:.3f})'
            )
            state.goal_msg = None
            state.motion_started_time = None
            state.goal_received_time = None
            state.reached_or_failed = True
            return

        current_yaw = self._yaw_from_quaternion(odom_pose.orientation)
        target_yaw = math.atan2(dy, dx)
        yaw_error = self._normalize_angle(target_yaw - current_yaw)

        cmd = Twist()
        if abs(yaw_error) > self.yaw_tolerance:
            cmd.angular.z = max(
                -self.max_angular_speed,
                min(self.max_angular_speed, 1.5 * yaw_error),
            )
            cmd.linear.x = 0.0
        else:
            cmd.linear.x = min(self.max_linear_speed, 0.6 * distance)
            cmd.angular.z = max(
                -self.max_angular_speed,
                min(self.max_angular_speed, 1.2 * yaw_error),
            )

        self.cmd_publishers[robot_id].publish(cmd)

    def _handle_motion_failure(
        self,
        robot_id: str,
        state: RobotMotionState,
        status: str,
        reason: str,
    ):
        if state.goal_msg is None:
            return

        self._publish_zero_velocity(robot_id)
        goal_name = state.goal_name
        distance_error = None
        if state.odom_msg is not None:
            dx = state.goal_msg.pose.position.x - state.odom_msg.pose.pose.position.x
            dy = state.goal_msg.pose.position.y - state.odom_msg.pose.pose.position.y
            distance_error = math.hypot(dx, dy)

        self.get_logger().warning(f'[MOTION] {reason}')
        self._publish_status(robot_id, status, goal_name, distance_error)
        self._publish_blackbox_event(
            robot_id=robot_id,
            event_type='motion_failed',
            result='failed',
            goal_name=goal_name,
            description=f'SimpleWaypoint failed for {robot_id}: {reason}',
            severity='warn',
        )
        state.goal_msg = None
        state.motion_started_time = None
        state.goal_received_time = None
        state.reached_or_failed = True

    def _publish_zero_velocity(self, robot_id: str):
        self.cmd_publishers[robot_id].publish(Twist())

    def _publish_status(self, robot_id: str, status: str, goal_name: str, distance_error):
        payload = {
            'robot_id': robot_id,
            'status': status,
            'goal_name': goal_name or 'manual_goal',
            'distance_error': None if distance_error is None else round(distance_error, 4),
        }
        msg = String()
        msg.data = json.dumps(payload)
        self.status_publisher.publish(msg)

    def _publish_blackbox_event(
        self,
        robot_id: str,
        event_type: str,
        result: str,
        goal_name: str,
        description: str,
        severity: str,
    ):
        now = self.get_clock().now()
        event = BlackboxEvent()
        event.event_type = event_type
        event.source = f'simple_waypoint_controller/{robot_id}'
        event.severity = severity
        event.description = (
            f'task=SimpleWaypoint robot_id={robot_id} result={result} '
            f'goal_name={goal_name} {description}'
        )
        event.mission_time_sec = (now - self.mission_start_time).nanoseconds * 1e-9
        event.stamp = now.to_msg()
        self.blackbox_publisher.publish(event)

    def _yaw_from_quaternion(self, orientation) -> float:
        siny_cosp = 2.0 * (
            orientation.w * orientation.z + orientation.x * orientation.y
        )
        cosy_cosp = 1.0 - 2.0 * (
            orientation.y * orientation.y + orientation.z * orientation.z
        )
        return math.atan2(siny_cosp, cosy_cosp)

    def _normalize_angle(self, angle: float) -> float:
        while angle > math.pi:
            angle -= 2.0 * math.pi
        while angle < -math.pi:
            angle += 2.0 * math.pi
        return angle


def main(args=None):
    rclpy.init(args=args)
    node = SimpleWaypointController()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    except ExternalShutdownException:
        pass
    finally:
        if rclpy.ok():
            for robot_id in node.robot_ids:
                node._publish_zero_velocity(robot_id)
            node.destroy_node()
            rclpy.shutdown()


if __name__ == '__main__':
    main()
