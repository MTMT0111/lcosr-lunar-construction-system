#!/usr/bin/env python3

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import Command, LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue
from launch_ros.substitutions import FindPackageShare
from launch.substitutions import FindExecutable, PathJoinSubstitution


def _robot_description(robot_name: str, prefix: str, base_color: str):
    xacro_file = PathJoinSubstitution([
        FindPackageShare('lcosr_description'),
        'urdf',
        'lcosr_diff_drive.urdf.xacro',
    ])
    return ParameterValue(Command([
        FindExecutable(name='xacro'),
        ' ',
        xacro_file,
        ' ',
        f'robot_name:={robot_name}',
        ' ',
        f'prefix:={prefix}',
        ' ',
        f"base_color:='{base_color}'",
    ]), value_type=str)


def generate_launch_description():
    rviz_config = get_package_share_directory('lcosr_description') + '/rviz/display.rviz'

    robot_a_description = _robot_description('robot_a', 'robot_a_', '0.20 0.48 0.85 1.0')
    robot_b_description = _robot_description('robot_b', 'robot_b_', '0.88 0.38 0.20 1.0')

    return LaunchDescription([
        DeclareLaunchArgument(
            'rviz_config',
            default_value=rviz_config,
            description='RViz configuration file for the dual robot view',
        ),
        Node(
            package='robot_state_publisher',
            executable='robot_state_publisher',
            namespace='robot_a',
            name='robot_state_publisher',
            output='screen',
            parameters=[{'robot_description': robot_a_description}],
        ),
        Node(
            package='joint_state_publisher',
            executable='joint_state_publisher',
            namespace='robot_a',
            name='joint_state_publisher',
            output='screen',
            parameters=[{'robot_description': robot_a_description}],
        ),
        Node(
            package='robot_state_publisher',
            executable='robot_state_publisher',
            namespace='robot_b',
            name='robot_state_publisher',
            output='screen',
            parameters=[{'robot_description': robot_b_description}],
        ),
        Node(
            package='joint_state_publisher',
            executable='joint_state_publisher',
            namespace='robot_b',
            name='joint_state_publisher',
            output='screen',
            parameters=[{'robot_description': robot_b_description}],
        ),
        Node(
            package='tf2_ros',
            executable='static_transform_publisher',
            name='world_to_robot_a',
            output='screen',
            arguments=[
                '--x', '0.0',
                '--y', '0.0',
                '--z', '0.0',
                '--yaw', '0.0',
                '--pitch', '0.0',
                '--roll', '0.0',
                '--frame-id', 'world',
                '--child-frame-id', 'robot_a_base_link',
            ],
        ),
        Node(
            package='tf2_ros',
            executable='static_transform_publisher',
            name='world_to_robot_b',
            output='screen',
            arguments=[
                '--x', '1.0',
                '--y', '0.0',
                '--z', '0.0',
                '--yaw', '0.0',
                '--pitch', '0.0',
                '--roll', '0.0',
                '--frame-id', 'world',
                '--child-frame-id', 'robot_b_base_link',
            ],
        ),
        Node(
            package='rviz2',
            executable='rviz2',
            name='rviz2',
            output='screen',
            arguments=['-d', LaunchConfiguration('rviz_config')],
        ),
    ])
