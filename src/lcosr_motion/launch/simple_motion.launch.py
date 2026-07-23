#!/usr/bin/env python3

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    default_params = (
        get_package_share_directory('lcosr_motion') + '/config/motion_params.yaml'
    )

    return LaunchDescription([
        DeclareLaunchArgument(
            'params_file',
            default_value=default_params,
            description='YAML file with simple motion controller parameters',
        ),
        Node(
            package='lcosr_motion',
            executable='simple_waypoint_controller',
            name='simple_waypoint_controller',
            output='screen',
            parameters=[LaunchConfiguration('params_file')],
        ),
    ])
