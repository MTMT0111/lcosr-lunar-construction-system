#!/usr/bin/env python3

from launch import LaunchDescription
from launch_ros.actions import Node


def generate_launch_description():
    return LaunchDescription([
        Node(
            package='lcosr_memory',
            executable='memory_node',
            name='memory_node',
            output='screen',
            parameters=[],
        ),
        Node(
            package='lcosr_task_manager',
            executable='task_manager_node',
            name='task_manager_node',
            output='screen',
            parameters=[],
        ),
        Node(
            package='lcosr_quality_gate',
            executable='quality_gate_node',
            name='quality_gate_node',
            output='screen',
            parameters=[],
        ),
        Node(
            package='lcosr_blackbox',
            executable='blackbox_node',
            name='blackbox_node',
            output='screen',
            parameters=[],
        ),
        Node(
            package='lcosr_multi_robot',
            executable='role_manager_node',
            name='role_manager_node',
            output='screen',
            parameters=[],
        ),
    ])
