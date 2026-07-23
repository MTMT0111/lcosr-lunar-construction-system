#!/usr/bin/env python3

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    rviz_config = (
        get_package_share_directory('lcosr_visualization')
        + '/rviz/lcosr_v4f_demo.rviz'
    )

    return LaunchDescription([
        DeclareLaunchArgument(
            'rviz_config',
            default_value=rviz_config,
            description='RViz configuration for the LCOS-R V4F demo view',
        ),
        Node(
            package='tf2_ros',
            executable='static_transform_publisher',
            name='world_to_robot_a_odom',
            output='screen',
            arguments=[
                '--x', '0.0',
                '--y', '0.0',
                '--z', '0.0',
                '--yaw', '0.0',
                '--pitch', '0.0',
                '--roll', '0.0',
                '--frame-id', 'world',
                '--child-frame-id', 'robot_a_odom',
            ],
        ),
        Node(
            package='tf2_ros',
            executable='static_transform_publisher',
            name='world_to_robot_b_odom',
            output='screen',
            arguments=[
                '--x', '0.0',
                '--y', '0.0',
                '--z', '0.0',
                '--yaw', '0.0',
                '--pitch', '0.0',
                '--roll', '0.0',
                '--frame-id', 'world',
                '--child-frame-id', 'robot_b_odom',
            ],
        ),
        Node(
            package='lcosr_visualization',
            executable='mission_marker_node',
            name='mission_marker_node',
            output='screen',
        ),
        Node(
            package='rviz2',
            executable='rviz2',
            name='rviz2',
            output='screen',
            arguments=['-d', LaunchConfiguration('rviz_config')],
        ),
    ])
