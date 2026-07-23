# lcosr_multi_robot

LCOS-R multi-robot coordination package for `robot_a` and `robot_b`.

- V3.5: task-state driven role assignment
- V4B: role-driven goal dispatch into the V4A waypoint controller

## Build

```bash
cd ~/lcosr_ws
source /opt/ros/humble/setup.bash
colcon build --symlink-install
source install/setup.bash
```

## Start Role Manager

```bash
ros2 launch lcosr_multi_robot role_manager.launch.py
```

## Start Role Goal Dispatcher

```bash
ros2 launch lcosr_multi_robot role_goal_dispatcher.launch.py
```

For the full V4B stack, start Gazebo separately and then use bringup:

```bash
ros2 launch lcosr_bringup sim_two_robots.launch.py
ros2 launch lcosr_bringup lcosr_v4b_role_motion.launch.py
```

## Useful Checks

```bash
ros2 topic echo /lcosr/role_assignment
ros2 topic echo /lcosr/robot_a/goal_pose
ros2 topic echo /lcosr/robot_b/goal_pose
ros2 topic echo /lcosr/motion/status
ros2 topic echo /lcosr/blackbox/event
cat ~/.lcosr/reports/mission_report.json
```

## Deterministic Role Test

Validate `InsertCable`:

```bash
ros2 topic pub --once /lcosr/task/status std_msgs/msg/String \
'{"data":"{\"state\":\"InsertCable\"}"}'
```

Validate `RecoverIfFailed`:

```bash
ros2 topic pub --once /lcosr/task/status std_msgs/msg/String \
'{"data":"{\"state\":\"RecoverIfFailed\"}"}'
```

Expected role outputs:

- `robot_a -> Operator`
- `robot_b -> Anchor` for `InsertCable`
- `robot_b -> Inspector` for `RecoverIfFailed`

## V4B Goal Dispatch Test

Start the complete role-motion stack:

```bash
ros2 launch lcosr_bringup sim_two_robots.launch.py
ros2 launch lcosr_bringup lcosr_v4b_role_motion.launch.py
```

Inject `InsertCable`:

```bash
ros2 topic pub --once /lcosr/task/status std_msgs/msg/String \
'{"data":"{\"state\":\"InsertCable\"}"}'
```

Expected goal dispatch:

- `robot_a -> operator_pose`
- `robot_b -> anchor_pose`

Inject `RecoverIfFailed`:

```bash
ros2 topic pub --once /lcosr/task/status std_msgs/msg/String \
'{"data":"{\"state\":\"RecoverIfFailed\"}"}'
```

Expected goal dispatch:

- `robot_a -> operator_pose`
- `robot_b -> inspect_pose`

Acceptance topics:

```bash
ros2 topic echo /lcosr/role_assignment
ros2 topic echo /lcosr/robot_a/goal_pose
ros2 topic echo /lcosr/robot_b/goal_pose
ros2 topic echo /lcosr/motion/status
ros2 topic echo /lcosr/blackbox/event
```

Troubleshooting:

- If no goals are published, confirm `/lcosr/task/status` contains `{"state":"InsertCable"}` or `{"state":"RecoverIfFailed"}`.
- If roles publish but motion does not start, check `/lcosr/robot_a/goal_pose` and `/lcosr/robot_b/goal_pose`.
- If goals publish but robots do not move, verify Gazebo first with direct `/robot_a/cmd_vel` and `/robot_b/cmd_vel`.
