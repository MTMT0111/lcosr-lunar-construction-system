#!/usr/bin/env python3

from __future__ import annotations

import json
import math
from collections import deque
from dataclasses import dataclass
from typing import Optional

import numpy as np
import rclpy
from geometry_msgs.msg import PoseStamped, Twist
from nav_msgs.msg import OccupancyGrid, Odometry
from rclpy.node import Node
from sensor_msgs.msg import LaserScan
from std_msgs.msg import String
from visualization_msgs.msg import Marker, MarkerArray

UNKNOWN = -1
FREE = 0
OCCUPIED_THRESHOLD = 50


@dataclass
class Pose2D:
    x: float
    y: float
    yaw: float


@dataclass
class FrontierCluster:
    size: int
    centroid_x: float
    centroid_y: float
    goal_x: float
    goal_y: float
    score: float


def normalize_angle(angle: float) -> float:
    return math.atan2(math.sin(angle), math.cos(angle))


def quaternion_to_yaw(x: float, y: float, z: float, w: float) -> float:
    siny_cosp = 2.0 * (w * z + x * y)
    cosy_cosp = 1.0 - 2.0 * (y * y + z * z)
    return math.atan2(siny_cosp, cosy_cosp)


class FrontierExplorerNode(Node):
    def __init__(self) -> None:
        super().__init__('frontier_explorer_node')

        self.declare_parameter('robot_id', 'robot_a')
        self.declare_parameter('map_topic', '/map')
        self.declare_parameter('odom_topic', '/robot_a/odom')
        self.declare_parameter('scan_topic', '/robot_a/scan')
        self.declare_parameter('cmd_vel_topic', '/robot_a/cmd_vel')
        self.declare_parameter('status_topic', '/lcosr/slam/exploration_status')
        self.declare_parameter('frontier_marker_topic', '/lcosr/slam/frontiers')
        self.declare_parameter('goal_topic', '/lcosr/slam/current_exploration_goal')
        self.declare_parameter('linear_speed', 0.15)
        self.declare_parameter('angular_speed', 0.35)
        self.declare_parameter('goal_tolerance', 0.25)
        self.declare_parameter('yaw_tolerance', 0.25)
        self.declare_parameter('obstacle_stop_distance', 0.45)
        self.declare_parameter('frontier_min_cluster_size', 5)
        self.declare_parameter('unknown_ratio_stop_threshold', 0.05)
        self.declare_parameter('map_timeout_sec', 3.0)
        self.declare_parameter('odom_timeout_sec', 2.0)
        self.declare_parameter('stuck_timeout_sec', 8.0)
        self.declare_parameter('stuck_distance_epsilon', 0.05)
        self.declare_parameter('max_exploration_time_sec', 180.0)

        self.robot_id = str(self.get_parameter('robot_id').value)
        self.map_topic = str(self.get_parameter('map_topic').value)
        self.odom_topic = str(self.get_parameter('odom_topic').value)
        self.scan_topic = str(self.get_parameter('scan_topic').value)
        self.cmd_vel_topic = str(self.get_parameter('cmd_vel_topic').value)
        self.status_topic = str(self.get_parameter('status_topic').value)
        self.frontier_marker_topic = str(self.get_parameter('frontier_marker_topic').value)
        self.goal_topic = str(self.get_parameter('goal_topic').value)
        self.linear_speed = float(self.get_parameter('linear_speed').value)
        self.angular_speed = float(self.get_parameter('angular_speed').value)
        self.goal_tolerance = float(self.get_parameter('goal_tolerance').value)
        self.yaw_tolerance = float(self.get_parameter('yaw_tolerance').value)
        self.obstacle_stop_distance = float(self.get_parameter('obstacle_stop_distance').value)
        self.frontier_min_cluster_size = int(self.get_parameter('frontier_min_cluster_size').value)
        self.unknown_ratio_stop_threshold = float(self.get_parameter('unknown_ratio_stop_threshold').value)
        self.map_timeout_sec = float(self.get_parameter('map_timeout_sec').value)
        self.odom_timeout_sec = float(self.get_parameter('odom_timeout_sec').value)
        self.stuck_timeout_sec = float(self.get_parameter('stuck_timeout_sec').value)
        self.stuck_distance_epsilon = float(self.get_parameter('stuck_distance_epsilon').value)
        self.max_exploration_time_sec = float(self.get_parameter('max_exploration_time_sec').value)

        self.map_msg: Optional[OccupancyGrid] = None
        self.map_grid: Optional[np.ndarray] = None
        self.last_map_time = None
        self.current_pose: Optional[Pose2D] = None
        self.last_odom_time = None
        self.latest_scan: Optional[LaserScan] = None
        self.last_scan_time = None
        self.selected_goal: Optional[tuple[float, float]] = None
        self.selected_goal_time = None
        self.exploration_start_time = None
        self.terminal_state: Optional[str] = None
        self.terminal_detail = ''
        self.avoid_direction = 1.0
        self.avoid_start_time = None
        self.forward_motion_start_pose: Optional[Pose2D] = None
        self.forward_motion_start_time = None

        self.create_subscription(OccupancyGrid, self.map_topic, self.map_callback, 10)
        self.create_subscription(Odometry, self.odom_topic, self.odom_callback, 10)
        self.create_subscription(LaserScan, self.scan_topic, self.scan_callback, 10)
        self.cmd_pub = self.create_publisher(Twist, self.cmd_vel_topic, 10)
        self.status_pub = self.create_publisher(String, self.status_topic, 10)
        self.frontier_pub = self.create_publisher(MarkerArray, self.frontier_marker_topic, 10)
        self.goal_pub = self.create_publisher(PoseStamped, self.goal_topic, 10)
        self.create_timer(0.2, self.control_loop)

    def map_callback(self, msg: OccupancyGrid) -> None:
        self.map_msg = msg
        self.map_grid = np.array(msg.data, dtype=np.int16).reshape(msg.info.height, msg.info.width)
        self.last_map_time = self.get_clock().now()

    def odom_callback(self, msg: Odometry) -> None:
        orientation = msg.pose.pose.orientation
        self.current_pose = Pose2D(
            x=float(msg.pose.pose.position.x),
            y=float(msg.pose.pose.position.y),
            yaw=quaternion_to_yaw(
                orientation.x,
                orientation.y,
                orientation.z,
                orientation.w,
            ),
        )
        self.last_odom_time = self.get_clock().now()

    def scan_callback(self, msg: LaserScan) -> None:
        self.latest_scan = msg
        self.last_scan_time = self.get_clock().now()

    def control_loop(self) -> None:
        try:
            if self.terminal_state is not None:
                self.publish_zero_velocity()
                self.publish_status(self.terminal_state, self.terminal_detail, 0, None, 0.0)
                return

            if not self.has_recent_map():
                self.selected_goal = None
                self.publish_zero_velocity()
                self.publish_frontier_markers([])
                self.publish_status('WAITING_FOR_MAP', 'waiting_for_map', 0, None, 1.0)
                return

            if not self.has_recent_odom():
                self.selected_goal = None
                self.publish_zero_velocity()
                self.publish_status('WAITING_FOR_ODOM', 'waiting_for_odom', 0, None, self.unknown_ratio())
                return

            now = self.get_clock().now()
            if self.exploration_start_time is None:
                self.exploration_start_time = now

            elapsed = (now - self.exploration_start_time).nanoseconds / 1e9
            if elapsed > self.max_exploration_time_sec:
                self.set_terminal_state('TIMEOUT', 'max exploration time exceeded')
                return

            unknown_ratio = self.unknown_ratio()
            clusters = self.detect_frontiers()
            self.publish_frontier_markers(clusters)

            if unknown_ratio <= self.unknown_ratio_stop_threshold:
                self.set_terminal_state('COMPLETED', 'unknown ratio below stop threshold')
                return

            if not clusters:
                self.selected_goal = None
                self.publish_zero_velocity()
                self.publish_status('NO_FRONTIER', 'no_frontier_detected', 0, None, unknown_ratio)
                return

            if self.should_refresh_goal():
                selected_cluster = self.select_frontier(clusters)
                if selected_cluster is None:
                    self.publish_zero_velocity()
                    self.publish_status('NO_FRONTIER', 'frontier_selection_failed', 0, None, unknown_ratio)
                    return
                self.selected_goal = (selected_cluster.goal_x, selected_cluster.goal_y)
                self.selected_goal_time = now

            if self.selected_goal is None:
                self.publish_zero_velocity()
                self.publish_status('NO_FRONTIER', 'goal_not_available', len(clusters), None, unknown_ratio)
                return

            self.publish_goal(self.selected_goal[0], self.selected_goal[1])

            obstacle_distance = self.front_obstacle_distance()
            if obstacle_distance is not None and obstacle_distance < self.obstacle_stop_distance:
                self.handle_obstacle(obstacle_distance, len(clusters), unknown_ratio)
                return

            self.avoid_start_time = None
            self.advance_toward_goal(len(clusters), unknown_ratio)
        except Exception as exc:
            self.get_logger().error(f'Frontier explorer failed: {exc}')
            self.set_terminal_state('FAILED', str(exc))

    def has_recent_map(self) -> bool:
        if self.map_msg is None or self.last_map_time is None:
            return False
        age = (self.get_clock().now() - self.last_map_time).nanoseconds / 1e9
        return age <= self.map_timeout_sec

    def has_recent_odom(self) -> bool:
        if self.current_pose is None or self.last_odom_time is None:
            return False
        age = (self.get_clock().now() - self.last_odom_time).nanoseconds / 1e9
        return age <= self.odom_timeout_sec

    def unknown_ratio(self) -> float:
        if self.map_grid is None:
            return 1.0
        total = float(self.map_grid.size)
        if total <= 0.0:
            return 1.0
        unknown = float(np.count_nonzero(self.map_grid == UNKNOWN))
        return unknown / total

    def detect_frontiers(self) -> list[FrontierCluster]:
        if self.map_grid is None or self.map_msg is None:
            return []

        grid = self.map_grid
        free_mask = grid == FREE
        unknown_mask = grid == UNKNOWN

        padded_unknown = np.pad(unknown_mask, 1, mode='constant', constant_values=False)
        adjacent_unknown = np.zeros_like(free_mask, dtype=bool)
        for row_offset in (-1, 0, 1):
            for col_offset in (-1, 0, 1):
                if row_offset == 0 and col_offset == 0:
                    continue
                adjacent_unknown |= padded_unknown[
                    1 + row_offset : 1 + row_offset + grid.shape[0],
                    1 + col_offset : 1 + col_offset + grid.shape[1],
                ]
        frontier_mask = free_mask & adjacent_unknown

        visited = np.zeros_like(frontier_mask, dtype=bool)
        resolution = float(self.map_msg.info.resolution)
        origin_x = float(self.map_msg.info.origin.position.x)
        origin_y = float(self.map_msg.info.origin.position.y)
        robot_x = self.current_pose.x if self.current_pose is not None else 0.0
        robot_y = self.current_pose.y if self.current_pose is not None else 0.0
        clusters: list[FrontierCluster] = []

        height, width = frontier_mask.shape
        for row in range(height):
            for col in range(width):
                if not frontier_mask[row, col] or visited[row, col]:
                    continue

                queue: deque[tuple[int, int]] = deque([(row, col)])
                visited[row, col] = True
                cells: list[tuple[int, int]] = []

                while queue:
                    current_row, current_col = queue.popleft()
                    cells.append((current_row, current_col))
                    for row_offset in (-1, 0, 1):
                        for col_offset in (-1, 0, 1):
                            if row_offset == 0 and col_offset == 0:
                                continue
                            next_row = current_row + row_offset
                            next_col = current_col + col_offset
                            if next_row < 0 or next_row >= height or next_col < 0 or next_col >= width:
                                continue
                            if visited[next_row, next_col] or not frontier_mask[next_row, next_col]:
                                continue
                            visited[next_row, next_col] = True
                            queue.append((next_row, next_col))

                if len(cells) < self.frontier_min_cluster_size:
                    continue

                world_points = [
                    (
                        origin_x + (cell_col + 0.5) * resolution,
                        origin_y + (cell_row + 0.5) * resolution,
                    )
                    for cell_row, cell_col in cells
                ]
                centroid_x = sum(point[0] for point in world_points) / len(world_points)
                centroid_y = sum(point[1] for point in world_points) / len(world_points)
                goal_x, goal_y = min(
                    world_points,
                    key=lambda point: (point[0] - centroid_x) ** 2 + (point[1] - centroid_y) ** 2,
                )
                distance_cost = math.hypot(goal_x - robot_x, goal_y - robot_y)
                size_reward = 0.03 * len(cells)
                score = distance_cost - size_reward
                clusters.append(
                    FrontierCluster(
                        size=len(cells),
                        centroid_x=centroid_x,
                        centroid_y=centroid_y,
                        goal_x=goal_x,
                        goal_y=goal_y,
                        score=score,
                    )
                )

        clusters.sort(key=lambda cluster: cluster.score)
        return clusters

    def select_frontier(self, clusters: list[FrontierCluster]) -> Optional[FrontierCluster]:
        if not clusters:
            return None
        return min(clusters, key=lambda cluster: cluster.score)

    def should_refresh_goal(self) -> bool:
        if self.selected_goal is None or self.selected_goal_time is None:
            return True
        age = (self.get_clock().now() - self.selected_goal_time).nanoseconds / 1e9
        return age >= 2.0

    def handle_obstacle(self, obstacle_distance: float, frontier_count: int, unknown_ratio: float) -> None:
        if self.avoid_start_time is None:
            self.avoid_start_time = self.get_clock().now()
            self.avoid_direction = self.choose_avoid_direction()

        twist = Twist()
        twist.angular.z = self.avoid_direction * self.angular_speed
        self.cmd_pub.publish(twist)
        self.reset_forward_progress_tracking()

        avoid_elapsed = (self.get_clock().now() - self.avoid_start_time).nanoseconds / 1e9
        if avoid_elapsed > 2.0:
            self.selected_goal = None
            self.selected_goal_time = None
            self.avoid_start_time = None

        self.publish_status(
            'AVOIDING_OBSTACLE',
            f'obstacle_stop_distance:{obstacle_distance:.2f}',
            frontier_count,
            self.selected_goal,
            unknown_ratio,
        )

    def advance_toward_goal(self, frontier_count: int, unknown_ratio: float) -> None:
        if self.current_pose is None or self.selected_goal is None:
            self.publish_zero_velocity()
            return

        goal_x, goal_y = self.selected_goal
        dx = goal_x - self.current_pose.x
        dy = goal_y - self.current_pose.y
        distance = math.hypot(dx, dy)

        if distance <= self.goal_tolerance:
            self.selected_goal = None
            self.selected_goal_time = None
            self.publish_zero_velocity()
            self.reset_forward_progress_tracking()
            self.publish_status('EXPLORING', 'goal_reached_selecting_next', frontier_count, None, unknown_ratio)
            return

        yaw_to_goal = math.atan2(dy, dx)
        yaw_error = normalize_angle(yaw_to_goal - self.current_pose.yaw)

        twist = Twist()
        if abs(yaw_error) > self.yaw_tolerance:
            twist.angular.z = math.copysign(self.angular_speed, yaw_error)
            self.reset_forward_progress_tracking()
            detail = 'turning_to_frontier'
        else:
            twist.linear.x = self.linear_speed
            twist.angular.z = max(-self.angular_speed, min(self.angular_speed, yaw_error))
            detail = 'moving_to_frontier'
            self.update_forward_progress()

        self.cmd_pub.publish(twist)
        self.publish_status(
            'EXPLORING',
            detail,
            frontier_count,
            self.selected_goal,
            unknown_ratio,
        )

    def update_forward_progress(self) -> None:
        if self.current_pose is None:
            return
        now = self.get_clock().now()
        if self.forward_motion_start_pose is None or self.forward_motion_start_time is None:
            self.forward_motion_start_pose = Pose2D(
                x=self.current_pose.x,
                y=self.current_pose.y,
                yaw=self.current_pose.yaw,
            )
            self.forward_motion_start_time = now
            return

        elapsed = (now - self.forward_motion_start_time).nanoseconds / 1e9
        if elapsed < self.stuck_timeout_sec:
            return

        travelled = math.hypot(
            self.current_pose.x - self.forward_motion_start_pose.x,
            self.current_pose.y - self.forward_motion_start_pose.y,
        )
        if travelled < self.stuck_distance_epsilon:
            self.set_terminal_state('STUCK', 'odom progress below stuck threshold')
            return

        self.forward_motion_start_pose = Pose2D(
            x=self.current_pose.x,
            y=self.current_pose.y,
            yaw=self.current_pose.yaw,
        )
        self.forward_motion_start_time = now

    def reset_forward_progress_tracking(self) -> None:
        self.forward_motion_start_pose = None
        self.forward_motion_start_time = None

    def front_obstacle_distance(self) -> Optional[float]:
        if self.latest_scan is None:
            return None

        candidates = []
        for index, distance in enumerate(self.latest_scan.ranges):
            if not math.isfinite(distance):
                continue
            angle = self.latest_scan.angle_min + index * self.latest_scan.angle_increment
            if abs(angle) <= math.radians(25.0):
                candidates.append(distance)
        if not candidates:
            return None
        return min(candidates)

    def choose_avoid_direction(self) -> float:
        if self.latest_scan is None:
            return 1.0

        left_samples = []
        right_samples = []
        for index, distance in enumerate(self.latest_scan.ranges):
            if not math.isfinite(distance):
                continue
            angle = self.latest_scan.angle_min + index * self.latest_scan.angle_increment
            if math.radians(15.0) <= angle <= math.radians(80.0):
                left_samples.append(distance)
            elif -math.radians(80.0) <= angle <= -math.radians(15.0):
                right_samples.append(distance)

        left_clearance = sum(left_samples) / len(left_samples) if left_samples else 0.0
        right_clearance = sum(right_samples) / len(right_samples) if right_samples else 0.0
        return 1.0 if left_clearance >= right_clearance else -1.0

    def publish_goal(self, x: float, y: float) -> None:
        msg = PoseStamped()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.header.frame_id = 'map'
        msg.pose.position.x = float(x)
        msg.pose.position.y = float(y)
        msg.pose.position.z = 0.0
        msg.pose.orientation.w = 1.0
        self.goal_pub.publish(msg)

    def publish_frontier_markers(self, clusters: list[FrontierCluster]) -> None:
        delete_all = Marker()
        delete_all.action = Marker.DELETEALL

        centroids = Marker()
        centroids.header.frame_id = 'map'
        centroids.header.stamp = self.get_clock().now().to_msg()
        centroids.ns = 'frontiers'
        centroids.id = 0
        centroids.type = Marker.SPHERE_LIST
        centroids.action = Marker.ADD
        centroids.scale.x = 0.14
        centroids.scale.y = 0.14
        centroids.scale.z = 0.14
        centroids.color.a = 0.95
        centroids.color.r = 0.96
        centroids.color.g = 0.84
        centroids.color.b = 0.22

        selected = Marker()
        selected.header.frame_id = 'map'
        selected.header.stamp = self.get_clock().now().to_msg()
        selected.ns = 'frontiers'
        selected.id = 1
        selected.type = Marker.SPHERE
        selected.action = Marker.ADD if self.selected_goal is not None else Marker.DELETE
        selected.scale.x = 0.20
        selected.scale.y = 0.20
        selected.scale.z = 0.20
        selected.color.a = 0.95
        selected.color.r = 0.20
        selected.color.g = 0.92
        selected.color.b = 0.92

        for cluster in clusters:
            point = PoseStamped().pose.position
            point.x = float(cluster.goal_x)
            point.y = float(cluster.goal_y)
            point.z = 0.06
            centroids.points.append(point)

        if self.selected_goal is not None:
            selected.pose.position.x = float(self.selected_goal[0])
            selected.pose.position.y = float(self.selected_goal[1])
            selected.pose.position.z = 0.08
            selected.pose.orientation.w = 1.0

        self.frontier_pub.publish(MarkerArray(markers=[delete_all, centroids, selected]))

    def publish_zero_velocity(self) -> None:
        self.cmd_pub.publish(Twist())

    def publish_status(
        self,
        state: str,
        detail: str,
        frontier_count: int,
        selected_frontier: Optional[tuple[float, float]],
        unknown_ratio: float,
    ) -> None:
        msg = String()
        payload = {
            'robot_id': self.robot_id,
            'state': state,
            'frontier_count': int(frontier_count),
            'selected_frontier': [round(selected_frontier[0], 3), round(selected_frontier[1], 3)]
            if selected_frontier is not None
            else None,
            'unknown_ratio': round(float(unknown_ratio), 4),
            'detail': detail,
        }
        msg.data = json.dumps(payload)
        self.status_pub.publish(msg)

    def set_terminal_state(self, state: str, detail: str) -> None:
        if self.terminal_state is not None:
            return
        self.terminal_state = state
        self.terminal_detail = detail
        self.selected_goal = None
        self.selected_goal_time = None
        self.reset_forward_progress_tracking()
        self.publish_zero_velocity()
        self.get_logger().info(f'{state}: {detail}')


def main(args=None) -> None:
    rclpy.init(args=args)
    node = FrontierExplorerNode()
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
