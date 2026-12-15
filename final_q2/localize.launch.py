from pathlib import Path

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    map_path = LaunchConfiguration('map')
    amcl_params = str(Path(__file__).with_name('amcl_limopro.yaml'))
    return LaunchDescription([
        DeclareLaunchArgument('map'),
        Node(
            package='nav2_map_server', executable='map_server',
            name='map_server', output='screen',
            parameters=[{'yaml_filename': map_path, 'use_sim_time': False}],
        ),
        Node(
            package='nav2_amcl', executable='amcl', name='amcl',
            output='screen', parameters=[amcl_params],
        ),
        Node(
            package='nav2_lifecycle_manager', executable='lifecycle_manager',
            name='lifecycle_manager_localization', output='screen',
            parameters=[{
                'autostart': True, 'node_names': ['map_server', 'amcl'],
                'use_sim_time': False,
            }],
        ),
    ])
