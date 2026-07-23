# lcosr_visualization

LCOS-R RViz2 overlay package for V4F mission demos.

It adds optional marker overlays for:

- current task stage
- robot roles
- robot goals
- anchor / operator / inspect pose labels
- conductivity / insertion verification status

## Build

```bash
cd ~/lcosr_ws
source /opt/ros/humble/setup.bash
colcon build --symlink-install
source install/setup.bash
```

## Start Visualization

```bash
ros2 launch lcosr_visualization lcosr_v4f_visualization.launch.py
```

Or through bringup:

```bash
ros2 launch lcosr_bringup lcosr_v4f_visualization.launch.py
```

## Topics

Subscribes:

- `/lcosr/task/status`
- `/lcosr/role_assignment`
- `/lcosr/robot_a/goal_pose`
- `/lcosr/robot_b/goal_pose`
- `/lcosr/motion/status`
- `/lcosr/quality_gate/status`

Publishes:

- `/lcosr/visualization/mission_markers`

## Demo Flow

```bash
ros2 launch lcosr_bringup sim_two_robots.launch.py world_name:=enhanced_lunar_yard gui:=true
ros2 launch lcosr_bringup lcosr_v4f_conductivity_quality_mission.launch.py
ros2 launch lcosr_bringup lcosr_v4f_visualization.launch.py
```
