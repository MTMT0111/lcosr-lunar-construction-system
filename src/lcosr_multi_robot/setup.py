from glob import glob
import os

from setuptools import find_packages, setup


package_name = 'lcosr_multi_robot'

setup(
    name=package_name,
    version='0.3.5',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        (os.path.join('share', package_name, 'launch'), glob('launch/*.launch.py')),
        (os.path.join('share', package_name, 'config'), glob('config/*.yaml')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='Charles',
    maintainer_email='irischarles015@gmail.com',
    description='Fluid multi-robot role management for LCOS-R',
    license='MIT',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [
            'role_manager_node = lcosr_multi_robot.role_manager_node:main',
            'role_goal_dispatcher_node = lcosr_multi_robot.role_goal_dispatcher_node:main',
        ],
    },
)
