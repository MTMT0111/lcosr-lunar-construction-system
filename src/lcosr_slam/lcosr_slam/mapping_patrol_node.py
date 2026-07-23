#!/usr/bin/env python3

import json
import math
from dataclasses import dataclass
from typing import Optional

import rclpy
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry
from rclpy.node import Node
from std_msgs.msg import String


def normalize_angle(angle: float) -> float:
    return math.atan2(math.sin(angle), math.cos(angle))


def quaternion_to_yaw(x: float, y: float, z: float, w: float) -> float:
    siny_cosp = 2.0 * (w * z + x * y)
    cosy_cosp = 1.0 - 2.0 * (y * y + z * z)
    return math.atan2(siny_cosp, cosy_cosp)


@dataclass(frozen=True)
class PatrolStage:
    name: str
    command: str
    target: float = 0.0


@dataclass
class Pose2D:
    x: float
    y: float
    yaw: float


class MappingPatrolNode(Node):
    def __init__(self) -> None:
        super().__init__('mapping_patrol_node')

        self.declare_parameter('robot_id', 'robot_a')
        self.declare_parameter('odom_topic', '/robot_a/odom')
        self.declare_parameter('cmd_vel_topic', '/robot_a/cmd_vel')
        self.declare_parameter('status_topic', '/lcosr/slam/mapping_status')
        self.declare_parameter('linear_speed', 0.15)
        self.declare_parameter('angular_speed', 0.35)
        self.declare_parameter('forward_distance_tolerance', 0.08)
        self.declare_parameter('yaw_tolerance', 0.15)
        self.declare_parameter('odom_timeout_sec', 2.0)
        self.declare_parameter('max_stage_time_sec', 30.0)
        self.declare_parameter('auto_start', True)
        self.robot_id = self.get_parameter('robot_id').value
        self.odom_topic = self.get_parameter('odom_topic').value
        self.cmd_vel_topic = self.get_parameter('cmd_vel_topic').value
        self.status_topic = self.get_parameter('status_topic').value
        self.linear_speed = float(self.get_parameter('linear_speed').value)
        self.angular_speed = float(self.get_parameter('angular_speed').value)
        self.forward_tolerance = float(
            self.get_parameter('forward_distance_tolerance').value
        )
        self.yaw_tolerance = float(self.get_parameter('yaw_tolerance').value)
        self.odom_timeout_sec = float(self.get_parameter('odom_timeout_sec').value)
        self.max_stage_time_sec = float(self.get_parameter('max_stage_time_sec').value)
        self.auto_start = bool(self.get_parameter('auto_start').value)

        self.stages = [
            PatrolStage('rotate_scan_start', 'rotate', 2.0 * math.pi),
            PatrolStage('forward_long_1', 'forward', 1.2),
            PatrolStage('turn_left_1', 'turn_left', math.pi / 2.0),
            PatrolStage('forward_short_1', 'forward', 0.8),
            PatrolStage('turn_left_2', 'turn_left', math.pi / 2.0),
            PatrolStage('forward_long_2', 'forward', 1.2),
            PatrolStage('turn_left_3', 'turn_left', math.pi / 2.0),
            PatrolStage('forward_short_2', 'forward', 0.8),
            PatrolStage('rotate_scan_end', 'rotate', 2.0 * math.pi),
            PatrolStage('stop', 'stop', 0.0),
        ]

        self.odom_sub = self.create_subscription(
            Odometry,
            self.odom_topic,
            self.odom_callback,
            10,
        )
        self.cmd_pub = self.create_publisher(Twist, self.cmd_vel_topic, 10)
        self.status_pub = self.create_publisher(String, self.status_topic, 10)

        self.current_pose: Optional[Pose2D] = None
        self.last_odom_time = None
        self.started = False
        self.finished = False
        self.failed = False
        self.stage_index = -1
        self.stage_start_time = None
        self.stage_start_pose: Optional[Pose2D] = None
        self.turn_accumulated = 0.0
        self.last_turn_yaw = None

        self.publish_status('WAITING_FOR_ODOM', detail='waiting for first odom sample')
        self.control_timer = self.create_timer(0.1, self.control_loop)

    def odom_callback(self, msg: Odometry) -> None:
        yaw = quaternion_to_yaw(
            msg.pose.pose.orientation.x,
            msg.pose.pose.orientation.y,
            msg.pose.pose.orientation.z,
            msg.pose.pose.orientation.w,
        )
        self.current_pose = Pose2D(
            x=msg.pose.pose.position.x,
            y=msg.pose.pose.position.y,
            yaw=yaw,
        )
        self.last_odom_time = self.get_clock().now()

    def control_loop(self) -> None:
        if self.finished or self.failed:
            self.publish_zero_velocity()
            return

        if self.current_pose is None or self.last_odom_time is None:
            self.publish_zero_velocity()
            return

        if self.is_odom_stale():
            self.fail_patrol('odom timeout')
            return

        if not self.started:
            if not self.auto_start:
                self.publish_zero_velocity()
                return
            self.started = True
            self.advance_stage()
            return

        if self.stage_index < 0 or self.stage_index >= len(self.stages):
            self.complete_patrol()
            return

        if self.is_stage_timeout():
            self.fail_patrol(f'stage timeout at {self.current_stage.name}')
            return

        if self.current_stage.command in ('rotate', 'turn_left'):
            self.execute_turn_stage()
        elif self.current_stage.command == 'forward':
            self.execute_forward_stage()
        elif self.current_stage.command == 'stop':
            self.complete_patrol()
        else:
            self.fail_patrol(f'unknown stage command: {self.current_stage.command}')

    @property
    def current_stage(self) -> PatrolStage:
        return self.stages[self.stage_index]

    def advance_stage(self) -> None:
        self.stage_index += 1
        if self.stage_index >= len(self.stages):
            self.complete_patrol()
            return

        self.stage_start_time = self.get_clock().now()
        self.stage_start_pose = Pose2D(
            x=self.current_pose.x,
            y=self.current_pose.y,
            yaw=self.current_pose.yaw,
        )
        self.turn_accumulated = 0.0
        self.last_turn_yaw = self.current_pose.yaw
        self.publish_status(
            'RUNNING',
            detail=f'start {self.current_stage.name}',
        )

    def execute_turn_stage(self) -> None:
        yaw_delta = normalize_angle(self.current_pose.yaw - self.last_turn_yaw)
        self.turn_accumulated += abs(yaw_delta)
        self.last_turn_yaw = self.current_pose.yaw

        remaining = self.current_stage.target - self.turn_accumulated
        if remaining <= self.yaw_tolerance:
            self.publish_zero_velocity()
            self.advance_stage()
            return

        twist = Twist()
        twist.angular.z = self.angular_speed
        self.cmd_pub.publish(twist)

    def execute_forward_stage(self) -> None:
        dx = self.current_pose.x - self.stage_start_pose.x
        dy = self.current_pose.y - self.stage_start_pose.y
        traveled = math.hypot(dx, dy)
        remaining = self.current_stage.target - traveled

        if remaining <= self.forward_tolerance:
            self.publish_zero_velocity()
            self.advance_stage()
            return

        twist = Twist()
        twist.linear.x = self.linear_speed
        self.cmd_pub.publish(twist)

    def complete_patrol(self) -> None:
        self.finished = True
        self.publish_zero_velocity()
        self.publish_status('COMPLETED', detail='mapping patrol completed')
        self.get_logger().info('Mapping patrol completed.')

    def fail_patrol(self, reason: str) -> None:
        if self.failed:
            return
        self.failed = True
        self.publish_zero_velocity()
        self.publish_status('FAILED', detail=reason)
        self.get_logger().error(f'Mapping patrol failed: {reason}')

    def is_odom_stale(self) -> bool:
        age = (self.get_clock().now() - self.last_odom_time).nanoseconds / 1e9
        return age > self.odom_timeout_sec

    def is_stage_timeout(self) -> bool:
        elapsed = (self.get_clock().now() - self.stage_start_time).nanoseconds / 1e9
        return elapsed > self.max_stage_time_sec

    def publish_zero_velocity(self) -> None:
        self.cmd_pub.publish(Twist())

    def publish_status(self, status: str, detail: str = '') -> None:
        msg = String()
        payload = {
            'robot_id': self.robot_id,
            'status': status,
            'stage_index': self.stage_index,
            'stage_name': self.stages[self.stage_index].name
            if 0 <= self.stage_index < len(self.stages)
            else 'init',
            'detail': detail,
        }
        msg.data = json.dumps(payload)
        self.status_pub.publish(msg)


def main(args=None) -> None:
    rclpy.init(args=args)
    node = MappingPatrolNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.publish_zero_velocity()
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
