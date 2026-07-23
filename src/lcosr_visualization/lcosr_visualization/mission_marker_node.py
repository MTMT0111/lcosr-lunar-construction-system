#!/usr/bin/env python3

import json
from typing import Dict, Optional

from geometry_msgs.msg import PoseStamped
from lcosr_interfaces.msg import QualityGateStatus, RobotRole
import rclpy
from rclpy.node import Node
from std_msgs.msg import String
from visualization_msgs.msg import Marker, MarkerArray


class MissionMarkerNode(Node):
    def __init__(self):
        super().__init__('mission_marker_node')

        self.task_state = 'Idle'
        self.roles: Dict[str, str] = {'robot_a': 'Unknown', 'robot_b': 'Unknown'}
        self.goal_poses: Dict[str, Optional[PoseStamped]] = {
            'robot_a': None,
            'robot_b': None,
        }
        self.motion_status: Dict[str, str] = {'robot_a': 'IDLE', 'robot_b': 'IDLE'}
        self.quality_status = 'unknown'
        self.quality_reason = ''

        self.marker_publisher = self.create_publisher(
            MarkerArray, '/lcosr/visualization/mission_markers', 10
        )

        self.create_subscription(String, '/lcosr/task/status', self._on_task_status, 10)
        self.create_subscription(
            RobotRole, '/lcosr/role_assignment', self._on_role_assignment, 10
        )
        self.create_subscription(
            PoseStamped, '/lcosr/robot_a/goal_pose', self._on_robot_a_goal, 10
        )
        self.create_subscription(
            PoseStamped, '/lcosr/robot_b/goal_pose', self._on_robot_b_goal, 10
        )
        self.create_subscription(
            String, '/lcosr/motion/status', self._on_motion_status, 10
        )
        self.create_subscription(
            QualityGateStatus,
            '/lcosr/quality_gate/status',
            self._on_quality_status,
            10,
        )

        self.create_timer(0.2, self._publish_markers)
        self.get_logger().info('[VIS] Mission marker node started')

    def _on_task_status(self, msg: String):
        try:
            payload = json.loads(msg.data)
        except json.JSONDecodeError:
            return
        self.task_state = str(payload.get('state', self.task_state))

    def _on_role_assignment(self, msg: RobotRole):
        self.roles[msg.robot_id] = msg.role

    def _on_robot_a_goal(self, msg: PoseStamped):
        self.goal_poses['robot_a'] = msg

    def _on_robot_b_goal(self, msg: PoseStamped):
        self.goal_poses['robot_b'] = msg

    def _on_motion_status(self, msg: String):
        try:
            payload = json.loads(msg.data)
        except json.JSONDecodeError:
            return
        robot_id = str(payload.get('robot_id', ''))
        if robot_id in self.motion_status:
            self.motion_status[robot_id] = str(payload.get('status', 'UNKNOWN')).upper()

    def _on_quality_status(self, msg: QualityGateStatus):
        if msg.gate_name != 'InsertionVerified':
            return
        self.quality_status = msg.status
        self.quality_reason = msg.failure_reason

    def _publish_markers(self):
        markers = MarkerArray()
        timestamp = self.get_clock().now().to_msg()

        markers.markers.append(self._text_marker(
            marker_id=0,
            namespace='task',
            text=f'Task: {self.task_state}',
            x=0.4,
            y=0.0,
            z=1.55,
            r=0.95,
            g=0.95,
            b=0.95,
            stamp=timestamp,
            scale=0.18,
        ))
        markers.markers.append(self._text_marker(
            marker_id=1,
            namespace='roles',
            text=f'robot_a role: {self.roles.get("robot_a", "Unknown")}',
            x=-0.2,
            y=0.55,
            z=0.95,
            r=0.20,
            g=0.48,
            b=0.85,
            stamp=timestamp,
        ))
        markers.markers.append(self._text_marker(
            marker_id=2,
            namespace='roles',
            text=f'robot_b role: {self.roles.get("robot_b", "Unknown")}',
            x=1.0,
            y=0.55,
            z=0.95,
            r=0.88,
            g=0.38,
            b=0.20,
            stamp=timestamp,
        ))

        markers.markers.extend(self._goal_markers(
            'robot_a',
            goal=self.goal_poses['robot_a'],
            marker_id_base=10,
            color=(0.20, 0.48, 0.85),
            stamp=timestamp,
        ))
        markers.markers.extend(self._goal_markers(
            'robot_b',
            goal=self.goal_poses['robot_b'],
            marker_id_base=20,
            color=(0.88, 0.38, 0.20),
            stamp=timestamp,
        ))

        markers.markers.append(self._text_marker(
            marker_id=30,
            namespace='static_labels',
            text='operator_pose',
            x=1.2,
            y=0.2,
            z=0.28,
            r=0.22,
            g=0.58,
            b=0.86,
            stamp=timestamp,
            scale=0.12,
        ))
        markers.markers.append(self._text_marker(
            marker_id=31,
            namespace='static_labels',
            text='anchor_pose',
            x=1.0,
            y=-0.5,
            z=0.28,
            r=0.90,
            g=0.68,
            b=0.24,
            stamp=timestamp,
            scale=0.12,
        ))
        markers.markers.append(self._text_marker(
            marker_id=32,
            namespace='static_labels',
            text='inspect_pose',
            x=1.2,
            y=0.5,
            z=0.28,
            r=0.40,
            g=0.80,
            b=0.52,
            stamp=timestamp,
            scale=0.12,
        ))

        quality_text = f'InsertionVerified: {self.quality_status}'
        if self.quality_reason:
            quality_text += f' | {self.quality_reason}'
        markers.markers.append(self._text_marker(
            marker_id=40,
            namespace='quality',
            text=quality_text,
            x=2.15,
            y=-0.15,
            z=1.25,
            r=0.95 if self.quality_status == 'passed' else 0.95,
            g=0.95 if self.quality_status == 'passed' else 0.62,
            b=0.45 if self.quality_status == 'passed' else 0.45,
            stamp=timestamp,
            scale=0.13,
        ))

        motion_text = (
            f'robot_a: {self.motion_status.get("robot_a", "IDLE")} | '
            f'robot_b: {self.motion_status.get("robot_b", "IDLE")}'
        )
        markers.markers.append(self._text_marker(
            marker_id=41,
            namespace='quality',
            text=motion_text,
            x=1.15,
            y=-1.05,
            z=1.05,
            r=0.88,
            g=0.88,
            b=0.88,
            stamp=timestamp,
            scale=0.12,
        ))

        self.marker_publisher.publish(markers)

    def _goal_markers(self, robot_id: str, goal: Optional[PoseStamped], marker_id_base: int, color, stamp):
        markers = []
        if goal is None:
            return markers

        sphere = Marker()
        sphere.header.frame_id = 'world'
        sphere.header.stamp = stamp
        sphere.ns = 'goal_spheres'
        sphere.id = marker_id_base
        sphere.type = Marker.SPHERE
        sphere.action = Marker.ADD
        sphere.pose = goal.pose
        sphere.scale.x = 0.18
        sphere.scale.y = 0.18
        sphere.scale.z = 0.18
        sphere.color.a = 0.90
        sphere.color.r = color[0]
        sphere.color.g = color[1]
        sphere.color.b = color[2]
        sphere.lifetime.sec = 0
        markers.append(sphere)

        label = self._text_marker(
            marker_id=marker_id_base + 1,
            namespace='goal_labels',
            text=f'{robot_id} goal',
            x=goal.pose.position.x,
            y=goal.pose.position.y,
            z=goal.pose.position.z + 0.30,
            r=color[0],
            g=color[1],
            b=color[2],
            stamp=stamp,
            scale=0.11,
        )
        markers.append(label)
        return markers

    def _text_marker(self, marker_id: int, namespace: str, text: str, x: float, y: float, z: float,
                     r: float, g: float, b: float, stamp, scale: float = 0.14):
        marker = Marker()
        marker.header.frame_id = 'world'
        marker.header.stamp = stamp
        marker.ns = namespace
        marker.id = marker_id
        marker.type = Marker.TEXT_VIEW_FACING
        marker.action = Marker.ADD
        marker.pose.position.x = x
        marker.pose.position.y = y
        marker.pose.position.z = z
        marker.pose.orientation.w = 1.0
        marker.scale.z = scale
        marker.color.a = 1.0
        marker.color.r = r
        marker.color.g = g
        marker.color.b = b
        marker.text = text
        marker.lifetime.sec = 0
        return marker


def main(args=None):
    rclpy.init(args=args)
    node = MissionMarkerNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
