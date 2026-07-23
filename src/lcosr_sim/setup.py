from glob import glob
import os

from setuptools import find_packages, setup


package_name = 'lcosr_sim'


def package_files(directory):
    data_files = []
    for root, _, filenames in os.walk(directory):
        if not filenames:
            continue
        install_dir = os.path.join('share', package_name, root)
        file_paths = [os.path.join(root, filename) for filename in filenames]
        data_files.append((install_dir, file_paths))
    return data_files

setup(
    name=package_name,
    version='0.3.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        (os.path.join('share', package_name, 'launch'), glob('launch/*.launch.py')),
        (os.path.join('share', package_name, 'worlds'), glob('worlds/*')),
    ] + package_files('models') + package_files('materials') + package_files('scripts'),
    install_requires=['setuptools', 'numpy'],
    zip_safe=True,
    maintainer='Charles',
    maintainer_email='irischarles015@gmail.com',
    description='Gazebo Classic dual-robot simulation package for LCOS-R',
    license='MIT',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [
            'aruco_test_image_publisher = lcosr_sim.aruco_test_image_publisher:main',
        ],
    },
)
