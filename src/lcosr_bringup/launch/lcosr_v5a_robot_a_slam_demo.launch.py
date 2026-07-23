#!/usr/bin/env python3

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

    sim_launch = bringup_share + '/launch/sim_two_robots.launch.py'
    slam_launch = slam_share + '/launch/robot_a_slam.launch.py'
    rviz_config = slam_share + '/rviz/robot_a_slam.rviz'

    return LaunchDescription([
        DeclareLaunchArgument(
            'world_name',
            default_value='enhanced_lunar_yard',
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
            description='Start RViz2 with robot_a slam config',
        ),
        DeclareLaunchArgument(
            'use_sim_time',
            default_value='true',
            description='Use Gazebo simulation time for sim and SLAM nodes',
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
            PythonLaunchDescriptionSource(slam_launch),
            launch_arguments={
                'use_sim_time': LaunchConfiguration('use_sim_time'),
            }.items(),
        ),
        Node(
            package='rviz2',
            executable='rviz2',
            name='robot_a_slam_rviz',
            output='screen',
            arguments=['-d', rviz_config],
            parameters=[{'use_sim_time': ParameterValue(
                LaunchConfiguration('use_sim_time'),
                value_type=bool,
            )}],
            condition=IfCondition(LaunchConfiguration('rviz')),
        ),
    ])
