#!/usr/bin/env python3

from pathlib import Path

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description():
    slam_share = get_package_share_directory('lcosr_slam')
    nav2_launch = str(Path(slam_share) / 'launch' / 'robot_a_nav2.launch.py')
    default_params = str(Path(slam_share) / 'config' / 'nav2_robot_a.yaml')
    default_rviz = str(Path(slam_share) / 'rviz' / 'robot_a_nav2.rviz')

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
            'rviz_config',
            default_value=default_rviz,
            description='RViz config for robot_a Nav2 demo',
        ),
        DeclareLaunchArgument(
            'use_sim_time',
            default_value='true',
            description='Use Gazebo simulation time for Nav2 and RViz',
        ),
        DeclareLaunchArgument(
            'autostart',
            default_value='true',
            description='Automatically activate Nav2 lifecycle nodes',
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
            arguments=['-d', LaunchConfiguration('rviz_config')],
            parameters=[{'use_sim_time': ParameterValue(
                LaunchConfiguration('use_sim_time'),
                value_type=bool,
            )}],
        ),
    ])
