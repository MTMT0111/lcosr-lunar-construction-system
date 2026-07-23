from setuptools import find_packages, setup
import os
from glob import glob

package_name = 'lcosr_blackbox'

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
    description='Digital black box for LCOS-R mission recording',
    license='MIT',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [
            'blackbox_node = lcosr_blackbox.blackbox_node:main',
        ],
    },
)
