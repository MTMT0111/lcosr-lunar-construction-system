#!/usr/bin/env python3

from launch import LaunchDescription
from launch_ros.actions import Node


def generate_launch_description():
    return LaunchDescription([
        Node(
            package='lcosr_affordance',
            executable='affordance_node',
            name='affordance_node',
            output='screen',
            parameters=[],
        ),
    ])
