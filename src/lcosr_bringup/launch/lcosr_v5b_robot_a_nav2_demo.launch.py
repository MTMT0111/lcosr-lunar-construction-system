#!/usr/bin/env python3

from pathlib import Path

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.conditions import IfCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description():
    bringup_share = get_package_share_directory('lcosr_bringup')
    slam_share = get_package_share_directory('lcosr_slam')

    sim_launch = str(Path(bringup_share) / 'launch' / 'sim_two_robots.launch.py')
    nav2_launch = str(Path(slam_share) / 'launch' / 'robot_a_nav2.launch.py')
    default_params = str(Path(slam_share) / 'config' / 'nav2_robot_a.yaml')
    rviz_config = str(Path(slam_share) / 'rviz' / 'robot_a_nav2.rviz')

    return LaunchDescription([
        DeclareLaunchArgument(
            'world_name',
            default_value='enhanced_lunar_yard',
            description='World base name: simple_lunar_yard or enhanced_lunar_yard',
        ),
        DeclareLaunchArgument(
            'gui',
            default_value='true',
            description='Start Gazebo Classic GUI client',
        ),
        DeclareLaunchArgument(
            'rviz',
            default_value='true',
            description='Start RViz2 with robot_a Nav2 config',
        ),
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
            description='Use Gazebo simulation time for sim, Nav2, and RViz',
        ),
        DeclareLaunchArgument(
            'autostart',
            default_value='true',
            description='Automatically activate Nav2 lifecycle nodes',
        ),
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(sim_launch),
            launch_arguments={
                'world_name': LaunchConfiguration('world_name'),
                'gui': LaunchConfiguration('gui'),
                'use_sim_time': LaunchConfiguration('use_sim_time'),
            }.items(),
        ),
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(nav2_launch),
            launch_arguments={
                'map': LaunchConfiguration('map'),
                'params_file': LaunchConfiguration('params_file'),
                'use_sim_time': LaunchConfiguration('use_sim_time'),
                'autostart': LaunchConfiguration('autostart'),
            }.items(),
        ),
        Node(
            package='rviz2',
            executable='rviz2',
            name='robot_a_nav2_rviz',
            output='screen',
            arguments=['-d', rviz_config],
            parameters=[{'use_sim_time': ParameterValue(
                LaunchConfiguration('use_sim_time'),
                value_type=bool,
            )}],
            condition=IfCondition(LaunchConfiguration('rviz')),
        ),
    ])
