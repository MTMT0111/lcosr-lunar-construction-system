#!/usr/bin/env python3
# LCOS-R V2 Perception Launch File
# Starts: memory_node, aruco_detector_node, affordance_node, blackbox_node

from launch import LaunchDescription
from launch_ros.actions import Node


def generate_launch_description():
    return LaunchDescription([
        Node(
            package='lcosr_memory',
            executable='memory_node',
            name='memory_node',
            output='screen',
            parameters=[
                {'evidence_topic': '/lcosr/affordance/object_evidence'},
            ],
        ),

        Node(
            package='lcosr_perception',
            executable='aruco_detector_node',
            name='aruco_detector_node',
            output='screen',
            parameters=[],
        ),

        Node(
            package='lcosr_affordance',
            executable='affordance_node',
            name='affordance_node',
            output='screen',
            parameters=[],
        ),

        Node(
            package='lcosr_blackbox',
            executable='blackbox_node',
            name='blackbox_node',
            output='screen',
            parameters=[],
        ),
    ])
