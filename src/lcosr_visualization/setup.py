from glob import glob
import os

from setuptools import find_packages, setup


package_name = 'lcosr_visualization'

setup(
    name=package_name,
    version='0.4.6',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        (os.path.join('share', package_name, 'launch'), glob('launch/*.launch.py')),
        (os.path.join('share', package_name, 'rviz'), glob('rviz/*.rviz')),
        (os.path.join('share', package_name), ['README.md']),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='Charles',
    maintainer_email='irischarles015@gmail.com',
    description='RViz2 visualization helpers for LCOS-R mission demos',
    license='MIT',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [
            'mission_marker_node = lcosr_visualization.mission_marker_node:main',
        ],
    },
)
