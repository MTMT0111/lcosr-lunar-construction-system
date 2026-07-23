#!/usr/bin/env python3

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument(
            'image_topic',
            default_value='/camera/image_raw',
            description='Input camera image topic',
        ),
        DeclareLaunchArgument(
            'debug_image_topic',
            default_value='/lcosr/perception/debug_image',
            description='Annotated debug image topic',
        ),
        DeclareLaunchArgument(
            'source_robot',
            default_value='robot_a',
            description='Robot name written into ObjectEvidence',
        ),
        DeclareLaunchArgument(
            'source_sensor',
            default_value='camera',
            description='Sensor name written into ObjectEvidence',
        ),
        Node(
            package='lcosr_perception',
            executable='aruco_detector_node',
            name='aruco_detector_node',
            output='screen',
            parameters=[
                {
                    'image_topic': LaunchConfiguration('image_topic'),
                    'debug_image_topic': LaunchConfiguration('debug_image_topic'),
                    'source_robot': LaunchConfiguration('source_robot'),
                    'source_sensor': LaunchConfiguration('source_sensor'),
                },
            ],
        ),
    ])
