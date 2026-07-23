#!/usr/bin/env python3

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription, OpaqueFunction, SetEnvironmentVariable
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import Command, EnvironmentVariable, FindExecutable, LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue
from launch_ros.substitutions import FindPackageShare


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


def _launch_setup(context, *args, **kwargs):
    gazebo_launch = (
        get_package_share_directory('gazebo_ros') + '/launch/gazebo.launch.py'
    )
    sim_share = get_package_share_directory('lcosr_sim')
    world_name = LaunchConfiguration('world_name').perform(context).strip()
    if not world_name.endswith('.world'):
        world_name = f'{world_name}.world'
    world = os.path.join(sim_share, 'worlds', world_name)
    if not os.path.exists(world):
        raise RuntimeError(f'Gazebo world not found: {world}')

    if world_name in ('lunar_exploration.world', 'lunar_base.world'):
        heightmap = os.path.join(sim_share, 'materials', 'textures', 'lunar_heightmap.png')
        material_scripts = os.path.join(sim_share, 'materials', 'scripts')
        material_textures = os.path.join(sim_share, 'materials', 'textures')
        with open(world, 'r', encoding='utf-8') as handle:
            world_content = handle.read()
        replacements = {
            '__LUNAR_HEIGHTMAP_URI__': heightmap,
            '__LUNAR_MATERIAL_SCRIPTS_URI__': material_scripts,
            '__LUNAR_MATERIAL_TEXTURES_URI__': material_textures,
            '../materials/textures/lunar_heightmap.png': heightmap,
            '../materials/scripts': material_scripts,
            '../materials/textures': material_textures,
        }
        for needle, replacement in replacements.items():
            world_content = world_content.replace(needle, replacement)
        if '__LUNAR_' in world_content:
            raise RuntimeError(f'Unresolved lunar resource placeholder in {world}')
        generated_name = f"lcosr_{world_name.replace('.world', '')}.generated.world"
        generated_world = os.path.join('/tmp', generated_name)
        with open(generated_world, 'w', encoding='utf-8') as handle:
            handle.write(world_content)
        world = generated_world

    models_dir = sim_share + '/models'
    gui = LaunchConfiguration('gui')
    use_sim_time = LaunchConfiguration('use_sim_time')

    robot_a_description = _robot_description('robot_a', 'robot_a_', '0.20 0.48 0.85 1.0')
    robot_b_description = _robot_description('robot_b', 'robot_b_', '0.88 0.38 0.20 1.0')

    return [
        SetEnvironmentVariable(
            name='GAZEBO_MODEL_PATH',
            value=[
                EnvironmentVariable('GAZEBO_MODEL_PATH', default_value=''),
                os.pathsep,
                '/usr/share/gazebo-11/models',
                os.pathsep,
                models_dir,
            ],
        ),
        SetEnvironmentVariable(
            name='GAZEBO_RESOURCE_PATH',
            value=[
                EnvironmentVariable('GAZEBO_RESOURCE_PATH', default_value=''),
                os.pathsep,
                '/usr/share/gazebo-11',
                os.pathsep,
                sim_share,
            ],
        ),
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(gazebo_launch),
            launch_arguments={
                'world': world,
                'verbose': 'true',
                'gui': gui,
            }.items(),
        ),
        Node(
            package='robot_state_publisher',
            executable='robot_state_publisher',
            namespace='robot_a',
            name='robot_state_publisher',
            output='screen',
            parameters=[
                {'robot_description': robot_a_description},
                {'use_sim_time': ParameterValue(use_sim_time, value_type=bool)},
            ],
        ),
        Node(
            package='robot_state_publisher',
            executable='robot_state_publisher',
            namespace='robot_b',
            name='robot_state_publisher',
            output='screen',
            parameters=[
                {'robot_description': robot_b_description},
                {'use_sim_time': ParameterValue(use_sim_time, value_type=bool)},
            ],
        ),
        Node(
            package='gazebo_ros',
            executable='spawn_entity.py',
            name='spawn_robot_a',
            output='screen',
            arguments=[
                '-entity', 'robot_a',
                '-topic', '/robot_a/robot_description',
                '-x', '0.0',
                '-y', '0.0',
                '-z', '0.1',
            ],
        ),
        Node(
            package='gazebo_ros',
            executable='spawn_entity.py',
            name='spawn_robot_b',
            output='screen',
            arguments=[
                '-entity', 'robot_b',
                '-topic', '/robot_b/robot_description',
                '-x', '0.5',
                '-y', '-0.5',
                '-z', '0.1',
            ],
        ),
    ]


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument(
            'gui',
            default_value='true',
            description='Start Gazebo Classic client GUI',
        ),
        DeclareLaunchArgument(
            'world_name',
            default_value='enhanced_lunar_yard',
            description='Gazebo world base name: simple_lunar_yard, enhanced_lunar_yard, lunar_exploration, or lunar_base',
        ),
        DeclareLaunchArgument(
            'use_sim_time',
            default_value='true',
            description='Use Gazebo simulation time for robot state publishers',
        ),
        OpaqueFunction(function=_launch_setup),
    ])
