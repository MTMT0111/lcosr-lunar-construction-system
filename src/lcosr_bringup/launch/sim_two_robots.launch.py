#!/usr/bin/env python3

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration


def generate_launch_description():
    sim_launch = (
        get_package_share_directory('lcosr_sim')
        + '/launch/gazebo_two_robots.launch.py'
    )
    return LaunchDescription([
        DeclareLaunchArgument(
            'gui',
            default_value='true',
            description='Start Gazebo Classic GUI client',
        ),
        DeclareLaunchArgument(
            'world_name',
            default_value='enhanced_lunar_yard',
            description='World base name: simple_lunar_yard, enhanced_lunar_yard, lunar_exploration, or lunar_base',
        ),
        DeclareLaunchArgument(
            'use_sim_time',
            default_value='true',
            description='Use Gazebo simulation time for simulated robots',
        ),
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(sim_launch),
            launch_arguments={
                'gui': LaunchConfiguration('gui'),
                'world_name': LaunchConfiguration('world_name'),
                'use_sim_time': LaunchConfiguration('use_sim_time'),
            }.items(),
        ),
    ])
