#!/usr/bin/env python3
# LCOS-R Core Launch File
# Starts: memory_node, task_manager_node, quality_gate_node, blackbox_node

from launch import LaunchDescription
from launch_ros.actions import Node


def generate_launch_description():
    return LaunchDescription([
        # EW-CMF Memory Node
        Node(
            package='lcosr_memory',
            executable='memory_node',
            name='memory_node',
            output='screen',
            parameters=[],
        ),

        # Task Manager Node
        Node(
            package='lcosr_task_manager',
            executable='task_manager_node',
            name='task_manager_node',
            output='screen',
            parameters=[],
        ),

        # Quality Gate Node
        Node(
            package='lcosr_quality_gate',
            executable='quality_gate_node',
            name='quality_gate_node',
            output='screen',
            parameters=[],
        ),

        # Black Box Recorder Node
        Node(
            package='lcosr_blackbox',
            executable='blackbox_node',
            name='blackbox_node',
            output='screen',
            parameters=[],
        ),
    ])
