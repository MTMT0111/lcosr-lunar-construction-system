#!/usr/bin/env python3

from pathlib import Path

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, OpaqueFunction
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


NAV2_NODES = [
    'map_server',
    'amcl',
    'planner_server',
    'controller_server',
    'bt_navigator',
    'behavior_server',
    'waypoint_follower',
]


def _launch_setup(context, *args, **kwargs):
    map_file = LaunchConfiguration('map').perform(context).strip()
    if not map_file:
        raise RuntimeError(
            'V5B requires map:=/path/to/enhanced_lunar_yard.yaml. '
            'Generate it first with V5A-C map_saver_cli.'
        )

    map_path = Path(map_file).expanduser()
    if not map_path.exists():
        raise RuntimeError(
            f'V5B map file not found: {map_path}. '
            'Run V5A/V5A-C SLAM and save the map before starting Nav2.'
        )

    params_file = LaunchConfiguration('params_file')
    use_sim_time = ParameterValue(
        LaunchConfiguration('use_sim_time'),
        value_type=bool,
    )
    autostart = ParameterValue(
        LaunchConfiguration('autostart'),
        value_type=bool,
    )

    common_params = [
        params_file,
        {'use_sim_time': use_sim_time},
    ]
    cmd_vel_remaps = [
        ('cmd_vel', '/robot_a/cmd_vel'),
        ('/cmd_vel', '/robot_a/cmd_vel'),
    ]

    return [
        Node(
            package='nav2_map_server',
            executable='map_server',
            name='map_server',
            output='screen',
            parameters=[
                params_file,
                {
                    'use_sim_time': use_sim_time,
                    'yaml_filename': str(map_path),
                },
            ],
        ),
        Node(
            package='nav2_amcl',
            executable='amcl',
            name='amcl',
            output='screen',
            parameters=common_params,
        ),
        Node(
            package='nav2_planner',
            executable='planner_server',
            name='planner_server',
            output='screen',
            parameters=common_params,
        ),
        Node(
            package='nav2_controller',
            executable='controller_server',
            name='controller_server',
            output='screen',
            parameters=common_params,
            remappings=cmd_vel_remaps,
        ),
        Node(
            package='nav2_bt_navigator',
            executable='bt_navigator',
            name='bt_navigator',
            output='screen',
            parameters=common_params,
        ),
        Node(
            package='nav2_behaviors',
            executable='behavior_server',
            name='behavior_server',
            output='screen',
            parameters=common_params,
            remappings=cmd_vel_remaps,
        ),
        Node(
            package='nav2_waypoint_follower',
            executable='waypoint_follower',
            name='waypoint_follower',
            output='screen',
            parameters=common_params,
        ),
        Node(
            package='nav2_lifecycle_manager',
            executable='lifecycle_manager',
            name='lifecycle_manager_navigation',
            output='screen',
            parameters=[{
                'use_sim_time': use_sim_time,
                'autostart': autostart,
                'node_names': NAV2_NODES,
            }],
        ),
    ]


def generate_launch_description():
    slam_share = get_package_share_directory('lcosr_slam')
    default_params = str(Path(slam_share) / 'config' / 'nav2_robot_a.yaml')

    return LaunchDescription([
        DeclareLaunchArgument(
            'map',
            default_value='',
            description='Path to a saved occupancy map YAML for Nav2/AMCL',
        ),
        DeclareLaunchArgument(
            'params_file',
            default_value=default_params,
            description='Nav2 parameter file for robot_a',
        ),
        DeclareLaunchArgument(
            'use_sim_time',
            default_value='true',
            description='Use Gazebo simulation time for Nav2',
        ),
        DeclareLaunchArgument(
            'autostart',
            default_value='true',
            description='Automatically activate Nav2 lifecycle nodes',
        ),
        OpaqueFunction(function=_launch_setup),
    ])
