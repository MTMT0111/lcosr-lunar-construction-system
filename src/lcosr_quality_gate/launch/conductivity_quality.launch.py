#!/usr/bin/env python3

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    rules_file = (
        get_package_share_directory('lcosr_quality_gate')
        + '/config/quality_rules.yaml'
    )
    fail_mode = LaunchConfiguration('fail_mode')

    return LaunchDescription([
        DeclareLaunchArgument(
            'fail_mode',
            default_value='false',
            description='Publish failing conductivity evidence for validation',
        ),
        Node(
            package='lcosr_quality_gate',
            executable='conductivity_simulator_node',
            name='conductivity_simulator_node',
            output='screen',
            parameters=[{
                'fail_mode': fail_mode,
            }],
        ),
        Node(
            package='lcosr_quality_gate',
            executable='insertion_quality_evaluator_node',
            name='insertion_quality_evaluator_node',
            output='screen',
            parameters=[{
                'quality_rules_file': rules_file,
            }],
        ),
    ])
