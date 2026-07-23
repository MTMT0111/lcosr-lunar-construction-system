#!/usr/bin/env python3

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch_ros.actions import Node


def generate_launch_description():
    motion_params = (
        get_package_share_directory('lcosr_motion')
        + '/config/motion_params.yaml'
    )
    scenario_file = (
        get_package_share_directory('lcosr_mission')
        + '/config/demo_scenario_quality_gated.yaml'
    )

    return LaunchDescription([
        Node(
            package='lcosr_memory',
            executable='memory_node',
            name='memory_node',
            output='screen',
            parameters=[],
        ),
        Node(
            package='lcosr_quality_gate',
            executable='quality_gate_node',
            name='quality_gate_node',
            output='screen',
            parameters=[{
                'auto_simulate': False,
            }],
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
        Node(
            package='lcosr_multi_robot',
            executable='role_goal_dispatcher_node',
            name='role_goal_dispatcher_node',
            output='screen',
            parameters=[],
        ),
        Node(
            package='lcosr_motion',
            executable='simple_waypoint_controller',
            name='simple_waypoint_controller',
            output='screen',
            parameters=[motion_params],
        ),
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
