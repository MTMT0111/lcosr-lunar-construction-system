#!/usr/bin/env python3

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch_ros.actions import Node


def generate_launch_description():
    scenario_file = (
        get_package_share_directory('lcosr_mission')
        + '/config/demo_scenario_quality_gated.yaml'
    )

    return LaunchDescription([
        Node(
            package='lcosr_mission',
            executable='scenario_runner_node',
            name='quality_scenario_runner_node',
            output='screen',
            parameters=[{
                'scenario_file': scenario_file,
                'auto_start': True,
                'start_delay_sec': 2.0,
            }],
        ),
    ])
