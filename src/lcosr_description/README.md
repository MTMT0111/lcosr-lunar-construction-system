# lcosr_description

LCOS-R V3 low-cost differential drive robot description package.

## Features

- `urdf/lcosr_diff_drive.urdf.xacro` provides a low-cost diff-drive base.
- Supports `robot_name`, `prefix`, and `base_color` xacro arguments.
- Includes wheel joints, caster, camera mount, lidar mount, inertial data, and Gazebo Classic plugins.
- Includes a Gazebo Classic RGB camera sensor on `camera_link` with namespaced `camera/image_raw` and `camera/camera_info`.
- Includes `display_two_robots.launch.py` and `rviz/display.rviz` for a dual-robot RViz view.

## Build

```bash
cd ~/lcosr_ws
source /opt/ros/humble/setup.bash
colcon build --symlink-install
source install/setup.bash
```

## RViz Dual Robot Display

```bash
ros2 launch lcosr_description display_two_robots.launch.py
```

## Useful Checks

```bash
ros2 topic echo /robot_a/joint_states --once
ros2 topic echo /tf_static --once
```

## Gazebo Camera Topics

When the robot is spawned in Gazebo Classic, each robot publishes:

```bash
/robot_a/camera/image_raw
/robot_a/camera/camera_info
/robot_b/camera/image_raw
/robot_b/camera/camera_info
```
