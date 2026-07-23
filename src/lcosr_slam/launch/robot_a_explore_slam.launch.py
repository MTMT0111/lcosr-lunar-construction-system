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
    slam_share = get_package_share_directory('lcosr_slam')
    slam_launch = slam_share + '/launch/robot_a_slam.launch.py'
    default_slam_params = slam_share + '/config/slam_toolbox_robot_a.yaml'
    default_explorer_params = slam_share + '/config/frontier_explorer_robot_a.yaml'
    default_rviz = slam_share + '/rviz/explore_mapping.rviz'

    return LaunchDescription([
        DeclareLaunchArgument(
            'slam_params_file',
            default_value=default_slam_params,
            description='SLAM Toolbox parameter file for robot_a explore mapping',
        ),
        DeclareLaunchArgument(
            'explorer_params_file',
            default_value=default_explorer_params,
            description='Frontier explorer parameter file for robot_a',
        ),
        DeclareLaunchArgument(
            'rviz',
            default_value='false',
            description='Start RViz2 with the explore mapping config',
        ),
        DeclareLaunchArgument(
            'rviz_config',
            default_value=default_rviz,
            description='RViz config for frontier-based SLAM exploration',
        ),
        DeclareLaunchArgument(
            'use_sim_time',
            default_value='true',
            description='Use Gazebo simulation time for SLAM and explorer nodes',
        ),
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(slam_launch),
            launch_arguments={
                'slam_params_file': LaunchConfiguration('slam_params_file'),
                'use_sim_time': LaunchConfiguration('use_sim_time'),
            }.items(),
        ),
        Node(
            package='lcosr_slam',
            executable='frontier_explorer_node',
            name='frontier_explorer_node',
            output='screen',
            parameters=[
                LaunchConfiguration('explorer_params_file'),
                {'use_sim_time': ParameterValue(
                    LaunchConfiguration('use_sim_time'),
                    value_type=bool,
                )},
            ],
        ),
        Node(
            package='rviz2',
            executable='rviz2',
            name='robot_a_explore_mapping_rviz',
            output='screen',
            arguments=['-d', LaunchConfiguration('rviz_config')],
            parameters=[{'use_sim_time': ParameterValue(
                LaunchConfiguration('use_sim_time'),
                value_type=bool,
            )}],
            condition=IfCondition(LaunchConfiguration('rviz')),
        ),
    ])
