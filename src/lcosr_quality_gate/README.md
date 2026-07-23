# lcosr_quality_gate

LCOS-R quality gate package for mission gating, conductivity evidence bridging,
manual quality debug publishing, and V4G serial-backed conductivity inputs.

## Build

```bash
cd ~/lcosr_ws
source /opt/ros/humble/setup.bash
colcon build --symlink-install
source install/setup.bash
```

## Nodes

- `quality_gate_node`: legacy auto/manual quality gate simulator
- `quality_test_publisher`: debug-only manual quality gate injector
- `conductivity_simulator_node`: emits `/lcosr/conductivity/status`
- `insertion_quality_evaluator_node`: converts conductivity evidence into
  `InsertionVerified` on `/lcosr/quality_gate/status`

For real serial hardware input, use `lcosr_hardware_bridge` and keep this
evaluator node unchanged.

## Conductivity Bridge Launch

```bash
ros2 launch lcosr_quality_gate conductivity_quality.launch.py
```

## V4F Test Flow

```bash
rm -f ~/.lcosr/memory.db
ros2 launch lcosr_bringup sim_two_robots.launch.py
ros2 launch lcosr_bringup lcosr_v4f_conductivity_quality_mission.launch.py
ros2 run lcosr_sim aruco_test_image_publisher
ros2 launch lcosr_perception perception.launch.py \
  image_topic:=/lcosr/test/aruco_image \
  debug_image_topic:=/lcosr/perception/debug_image \
  source_robot:=robot_a \
  source_sensor:=test_image
ros2 launch lcosr_affordance affordance.launch.py
ros2 topic echo /lcosr/conductivity/status
ros2 topic echo /lcosr/quality_gate/status
ros2 topic echo /lcosr/blackbox/event
cat ~/.lcosr/reports/mission_report.json
```

## Fail-Mode Check

```bash
ros2 launch lcosr_quality_gate conductivity_quality.launch.py \
  fail_mode:=true
```

Or directly in bringup by overriding the simulator parameter.

## Troubleshooting

- If `ConductivityCheck` never passes, inspect `/lcosr/conductivity/status`.
- If conductivity publishes but quality does not pass, inspect `~/.lcosr/memory.db`
  and confirm `connector_base` exists in `objects`.
- If `InsertionVerified` stays `failed`, compare the evidence against
  `config/quality_rules.yaml`.
