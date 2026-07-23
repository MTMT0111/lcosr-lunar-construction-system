#!/usr/bin/env python3

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch_ros.actions import Node


def generate_launch_description():
    config_file = (
        get_package_share_directory('lcosr_slam')
        + '/config/mapping_patrol.yaml'
    )

    return LaunchDescription([
        Node(
            package='lcosr_slam',
            executable='mapping_patrol_node',
            name='mapping_patrol_node',
            output='screen',
            parameters=[config_file],
        ),
    ])
