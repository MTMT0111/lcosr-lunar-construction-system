from setuptools import find_packages, setup
import os
from glob import glob

package_name = 'lcosr_memory'

setup(
    name=package_name,
    version='0.1.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        (os.path.join('share', package_name, 'launch'), glob('launch/*.launch.py')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='Charles',
    maintainer_email='irischarles015@gmail.com',
    description='EW-CMF memory node for LCOS-R',
    license='MIT',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [
            'memory_node = lcosr_memory.memory_node:main',
        ],
    },
)
