#!/usr/bin/env python3

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration


def generate_launch_description():
    bringup_share = get_package_share_directory('lcosr_bringup')
    slam_share = get_package_share_directory('lcosr_slam')

    sim_launch = bringup_share + '/launch/sim_two_robots.launch.py'
    explore_launch = slam_share + '/launch/robot_a_explore_slam.launch.py'

    return LaunchDescription([
        DeclareLaunchArgument(
            'world_name',
            default_value='lunar_exploration',
            description='World base name: simple_lunar_yard, enhanced_lunar_yard, or lunar_exploration',
        ),
        DeclareLaunchArgument(
            'gui',
            default_value='true',
            description='Start Gazebo Classic GUI client',
        ),
        DeclareLaunchArgument(
            'rviz',
            default_value='true',
            description='Start RViz2 for frontier exploration mapping',
        ),
        DeclareLaunchArgument(
            'use_sim_time',
            default_value='true',
            description='Use Gazebo simulation time for all V5A-D nodes',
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
            PythonLaunchDescriptionSource(explore_launch),
            launch_arguments={
                'rviz': LaunchConfiguration('rviz'),
                'use_sim_time': LaunchConfiguration('use_sim_time'),
            }.items(),
        ),
    ])
