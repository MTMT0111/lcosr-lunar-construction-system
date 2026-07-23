from setuptools import find_packages, setup
import os
from glob import glob

package_name = 'lcosr_quality_gate'

setup(
    name=package_name,
    version='0.1.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        (os.path.join('share', package_name, 'launch'), glob('launch/*.launch.py')),
        (os.path.join('share', package_name, 'config'), glob('config/*.yaml')),
        (os.path.join('share', package_name), ['README.md']),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='Charles',
    maintainer_email='irischarles015@gmail.com',
    description='Quality gate node for LCOS-R',
    license='MIT',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [
            'quality_gate_node = lcosr_quality_gate.quality_gate_node:main',
            'quality_test_publisher = lcosr_quality_gate.quality_test_publisher:main',
            'conductivity_simulator_node = lcosr_quality_gate.conductivity_simulator_node:main',
            'insertion_quality_evaluator_node = lcosr_quality_gate.insertion_quality_evaluator_node:main',
        ],
    },
)
