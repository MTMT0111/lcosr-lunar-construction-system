#!/usr/bin/env python3

from launch import LaunchDescription
from launch_ros.actions import Node


def generate_launch_description():
    return LaunchDescription([
        Node(
            package='lcosr_multi_robot',
            executable='role_goal_dispatcher_node',
            name='role_goal_dispatcher_node',
            output='screen',
            parameters=[],
        ),
    ])
