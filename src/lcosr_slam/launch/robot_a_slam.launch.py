#!/usr/bin/env python3

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description():
    params_file = (
        get_package_share_directory('lcosr_slam')
        + '/config/slam_toolbox_robot_a.yaml'
    )

    return LaunchDescription([
        DeclareLaunchArgument(
            'slam_params_file',
            default_value=params_file,
            description='SLAM Toolbox parameter file for robot_a mapping',
        ),
        DeclareLaunchArgument(
            'use_sim_time',
            default_value='true',
            description='Use simulation time for SLAM Toolbox',
        ),
        Node(
            package='slam_toolbox',
            executable='async_slam_toolbox_node',
            name='async_slam_toolbox_node',
            output='screen',
            parameters=[
                LaunchConfiguration('slam_params_file'),
                {'use_sim_time': ParameterValue(
                    LaunchConfiguration('use_sim_time'),
                    value_type=bool,
                )},
            ],
        ),
    ])
