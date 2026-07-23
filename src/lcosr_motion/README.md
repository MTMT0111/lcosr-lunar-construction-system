# lcosr_motion

LCOS-R V4A simple waypoint motion control for `robot_a` and `robot_b`.

## Build

```bash
cd ~/lcosr_ws
source /opt/ros/humble/setup.bash
colcon build --symlink-install
source install/setup.bash
```

## Start

Start Gazebo first:

```bash
ros2 launch lcosr_bringup sim_two_robots.launch.py
```

Then start the controller:

```bash
ros2 launch lcosr_motion simple_motion.launch.py
```

## Send Test Goals

```bash
ros2 run lcosr_motion goal_sequence_publisher --robot robot_a --goal operator_pose
ros2 run lcosr_motion goal_sequence_publisher --robot robot_b --goal anchor_pose
```

Manual goal publish is also supported:

```bash
ros2 topic pub -1 /lcosr/robot_a/goal_pose geometry_msgs/msg/PoseStamped \
"{header: {frame_id: manual_goal}, pose: {position: {x: 0.8, y: 0.0, z: 0.0}, orientation: {w: 1.0}}}"
```

## Inspect

```bash
ros2 topic echo /lcosr/motion/status
ros2 topic echo /lcosr/blackbox/event
ros2 topic echo /robot_b/cmd_vel
ros2 topic echo /robot_b/odom --once
```

## End-to-End Acceptance

```bash
ros2 launch lcosr_bringup sim_two_robots.launch.py
ros2 launch lcosr_motion simple_motion.launch.py

ros2 run lcosr_motion goal_sequence_publisher --robot robot_b --goal anchor_pose
ros2 run lcosr_motion goal_sequence_publisher --robot robot_a --goal operator_pose
```

Expected result:

- `robot_b` publishes `STARTED` then `REACHED`
- `robot_a` publishes `STARTED` then `REACHED`
- `/lcosr/blackbox/event` includes `motion_reached`
- both `/robot_a/cmd_vel` and `/robot_b/cmd_vel` return to zero after arrival

## Failure Path Check

Without Gazebo, the controller should fail safely after `odom_timeout_sec`:

```bash
ros2 launch lcosr_motion simple_motion.launch.py
ros2 topic pub -1 /lcosr/robot_b/goal_pose geometry_msgs/msg/PoseStamped \
"{header: {frame_id: anchor_pose}, pose: {position: {x: 1.0, y: -0.5, z: 0.0}, orientation: {w: 1.0}}}"
ros2 topic echo /lcosr/motion/status
ros2 topic echo /lcosr/blackbox/event
```

Expected result:

- `STARTED` appears first
- then `FAILED`
- blackbox records `motion_failed`

## Troubleshooting

- `goal_sequence_publisher` should return on its own within a few seconds. If it does not, re-source `install/setup.bash` and rebuild `lcosr_motion`.
- If `/lcosr/motion/status` shows `STARTED` but the robot does not move, verify the simulation layer directly:

```bash
ros2 topic pub /robot_a/cmd_vel geometry_msgs/msg/Twist \
"{linear: {x: 0.2}, angular: {z: 0.0}}" -r 10
ros2 topic echo /robot_a/odom --once
```

If odom does not change under direct `cmd_vel`, the issue is in Gazebo diff-drive actuation rather than `lcosr_motion`.
