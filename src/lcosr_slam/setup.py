from glob import glob
import os

from setuptools import find_packages, setup


package_name = 'lcosr_slam'


def package_files(directory):
    data_files = []
    if not os.path.isdir(directory):
        return data_files
    for root, _, filenames in os.walk(directory):
        if not filenames:
            continue
        install_dir = os.path.join('share', package_name, root)
        file_paths = [os.path.join(root, filename) for filename in filenames]
        data_files.append((install_dir, file_paths))
    return data_files


setup(
    name=package_name,
    version='0.5.1',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        (os.path.join('share', package_name, 'launch'), glob('launch/*.launch.py')),
        (os.path.join('share', package_name, 'config'), glob('config/*.yaml')),
        (os.path.join('share', package_name, 'rviz'), glob('rviz/*.rviz')),
        (os.path.join('share', package_name), ['README.md']),
    ] + package_files('maps'),
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='Charles',
    maintainer_email='irischarles015@gmail.com',
    description='SLAM Toolbox launch and RViz assets for LCOS-R robot_a demos',
    license='MIT',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [
            'mapping_patrol_node = lcosr_slam.mapping_patrol_node:main',
            'frontier_explorer_node = lcosr_slam.frontier_explorer_node:main',
        ],
    },
)
