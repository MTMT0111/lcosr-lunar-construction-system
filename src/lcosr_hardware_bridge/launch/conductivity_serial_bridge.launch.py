#!/usr/bin/env python3

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    config_file = (
        get_package_share_directory('lcosr_hardware_bridge')
        + '/config/conductivity_serial.yaml'
    )

    return LaunchDescription([
        DeclareLaunchArgument('port', default_value='/dev/ttyUSB0'),
        DeclareLaunchArgument('baudrate', default_value='115200'),
        DeclareLaunchArgument('allow_mock_stdin', default_value='false'),
        Node(
            package='lcosr_hardware_bridge',
            executable='conductivity_serial_bridge_node',
            name='conductivity_serial_bridge_node',
            output='screen',
            parameters=[
                config_file,
                {
                    'port': LaunchConfiguration('port'),
                    'baudrate': LaunchConfiguration('baudrate'),
                    'allow_mock_stdin': LaunchConfiguration('allow_mock_stdin'),
                },
            ],
        ),
    ])
