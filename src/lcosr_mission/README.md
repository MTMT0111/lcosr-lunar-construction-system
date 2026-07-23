# lcosr_mission

LCOS-R mission orchestration package for V4C deterministic runs, V4D
evidence-gated runs, V4E quality-gated runs, and V4F conductivity-bridged
quality-gated runs.

It publishes task-state sequences on `/lcosr/task/status`, waits for
`/lcosr/motion/status` reach confirmations, and can gate stage progression on:

- EW-CMF SQLite contents in `~/.lcosr/memory.db`
- `/lcosr/quality_gate/status` quality-gate results

## Build

```bash
cd ~/lcosr_ws
source /opt/ros/humble/setup.bash
colcon build --symlink-install
source install/setup.bash
```

## Start Scenario Runner

```bash
ros2 launch lcosr_mission scenario_runner.launch.py
```

## Start Evidence-Gated Scenario Runner

```bash
ros2 launch lcosr_mission evidence_scenario_runner.launch.py
```

## Start Quality-Gated Scenario Runner

```bash
ros2 launch lcosr_mission quality_scenario_runner.launch.py
```

For the complete V4C demo mission, start Gazebo separately and then use bringup:

```bash
ros2 launch lcosr_bringup sim_two_robots.launch.py
ros2 launch lcosr_bringup lcosr_v4c_demo_mission.launch.py
```

For the complete V4D evidence-gated mission:

```bash
ros2 launch lcosr_bringup sim_two_robots.launch.py
ros2 launch lcosr_bringup lcosr_v4d_evidence_mission.launch.py
```

For the complete V4E quality-gated mission:

```bash
ros2 launch lcosr_bringup sim_two_robots.launch.py
ros2 launch lcosr_bringup lcosr_v4e_quality_mission.launch.py
```

For the complete V4F conductivity-quality mission:

```bash
ros2 launch lcosr_bringup sim_two_robots.launch.py
ros2 launch lcosr_bringup lcosr_v4f_conductivity_quality_mission.launch.py
```

## Useful Checks

```bash
ros2 topic echo /lcosr/task/status
ros2 topic echo /lcosr/role_assignment
ros2 topic echo /lcosr/motion/status
ros2 topic echo /lcosr/blackbox/event
cat ~/.lcosr/reports/mission_report.json
```

## V4C Demo Mission Flow

The default scenario file publishes these stages:

1. `DetectObjects`
2. `BuildMemory`
3. `AssignRoles`
4. `InsertCable`
5. `RecoverIfFailed`
6. `InsertCable`
7. `ConductivityCheck`
8. `MissionReport`
9. `Complete`

Expected motion-gated behavior:

- First `InsertCable`: wait for `robot_a` and `robot_b` to report `REACHED`
- `RecoverIfFailed`: wait for `robot_b` to report `REACHED`
- Second `InsertCable`: wait again for `robot_a` and `robot_b`

## V4D Evidence-Gated Mission Flow

The evidence-gated scenario adds EW-CMF checks before motion stages advance:

1. `DetectObjects`: wait until the memory `objects` table contains at least one row
2. `BuildMemory`: wait until `connector_base` exists in SQLite
3. `AssignRoles`
4. `InsertCable`: re-check `connector_base`, then wait for `robot_a` and `robot_b`
5. `RecoverIfFailed`: wait for `robot_b`
6. `InsertCable`
7. `ConductivityCheck`
8. `MissionReport`
9. `Complete`

Recommended V4D test flow:

```bash
rm -f ~/.lcosr/memory.db
ros2 launch lcosr_bringup sim_two_robots.launch.py
ros2 launch lcosr_bringup lcosr_v4d_evidence_mission.launch.py
ros2 run lcosr_sim aruco_test_image_publisher
ros2 launch lcosr_perception perception.launch.py \
  image_topic:=/lcosr/test/aruco_image \
  debug_image_topic:=/lcosr/perception/debug_image \
  source_robot:=robot_a \
  source_sensor:=test_image
ros2 launch lcosr_affordance affordance.launch.py
sqlite3 ~/.lcosr/memory.db \
  "select id, object_type, affordances, risk_level, status from objects;"
```

## V4E Quality-Gated Mission Flow

The quality-gated scenario keeps all V4D evidence gates and adds a quality gate
before `MissionReport`:

1. `DetectObjects`: wait until the memory `objects` table contains at least one row
2. `BuildMemory`: wait until `connector_base` exists in SQLite
3. `AssignRoles`
4. `InsertCable`: re-check `connector_base`, then wait for `robot_a` and `robot_b`
5. `RecoverIfFailed`: wait for `robot_b`
6. `InsertCable`
7. `ConductivityCheck`: wait until `InsertionVerified` is `passed`
8. `MissionReport`
9. `Complete`

Recommended V4E test flow:

```bash
rm -f ~/.lcosr/memory.db
ros2 launch lcosr_bringup sim_two_robots.launch.py
ros2 launch lcosr_bringup lcosr_v4e_quality_mission.launch.py
ros2 run lcosr_sim aruco_test_image_publisher
ros2 launch lcosr_perception perception.launch.py \
  image_topic:=/lcosr/test/aruco_image \
  debug_image_topic:=/lcosr/perception/debug_image \
  source_robot:=robot_a \
  source_sensor:=test_image
ros2 launch lcosr_affordance affordance.launch.py
ros2 run lcosr_quality_gate quality_test_publisher \
  --gate InsertionVerified \
  --passed true \
  --score 0.95
```

## V4F Conductivity Evidence Bridge Flow

V4F keeps the V4D evidence gates and the V4E `ConductivityCheck` stage, but
replaces manual quality injection with automatic conductivity evidence:

1. `conductivity_simulator_node` waits for `ConductivityCheck`
2. It publishes `/lcosr/conductivity/status`
3. `insertion_quality_evaluator_node` validates:
   - `connector_base` exists in EW-CMF
   - `continuity=true`
   - `resistance_ohm <= max_resistance_ohm`
   - `contact_force_n` within range
4. It publishes `InsertionVerified` on `/lcosr/quality_gate/status`
5. `scenario_runner_node` sees `status=passed` and advances to `MissionReport`

## Troubleshooting

- If the scenario does not start, check `auto_start` and `start_delay_sec` in
  `scenario_runner.launch.py`.
- If a motion stage times out, inspect `/lcosr/motion/status` and verify both
  robots are publishing fresh `/robot_a/odom` and `/robot_b/odom`.
- If roles publish but goals do not, confirm `role_goal_dispatcher_node` is
  running and `/lcosr/task/status` contains JSON like `{"state":"InsertCable"}`.
- If V4D stays in `DetectObjects` or `BuildMemory`, inspect the SQLite database
  and `/lcosr/blackbox/event` for `memory_gate_waiting` and
  `memory_gate_passed`.
- If V4E stays in `ConductivityCheck`, inspect `/lcosr/quality_gate/status`
  and confirm `InsertionVerified` is published with `status=passed`.
