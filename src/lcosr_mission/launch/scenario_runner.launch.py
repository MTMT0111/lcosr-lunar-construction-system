#!/usr/bin/env python3

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    default_scenario = (
        get_package_share_directory('lcosr_mission') + '/config/demo_scenario.yaml'
    )

    return LaunchDescription([
        DeclareLaunchArgument(
            'scenario_file',
            default_value=default_scenario,
            description='YAML file defining the deterministic demo scenario',
        ),
        DeclareLaunchArgument(
            'auto_start',
            default_value='true',
            description='Whether to auto-start the scenario after the delay',
        ),
        DeclareLaunchArgument(
            'start_delay_sec',
            default_value='2.0',
            description='Delay before auto-starting the scenario',
        ),
        Node(
            package='lcosr_mission',
            executable='scenario_runner_node',
            name='scenario_runner_node',
            output='screen',
            parameters=[{
                'scenario_file': LaunchConfiguration('scenario_file'),
                'auto_start': LaunchConfiguration('auto_start'),
                'start_delay_sec': LaunchConfiguration('start_delay_sec'),
            }],
        ),
    ])
