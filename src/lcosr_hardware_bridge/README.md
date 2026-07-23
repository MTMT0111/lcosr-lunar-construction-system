# lcosr_hardware_bridge

LCOS-R hardware bridge package for real conductivity adapters over serial.

It converts Arduino / ESP32 / STM32 line-delimited JSON into
`/lcosr/conductivity/status`, where the existing V4F quality evaluator can
continue working unchanged.

## Build

```bash
cd ~/lcosr_ws
source /opt/ros/humble/setup.bash
colcon build --symlink-install
source install/setup.bash
```

## Launch Serial Bridge

```bash
ros2 launch lcosr_hardware_bridge conductivity_serial_bridge.launch.py \
  port:=/dev/ttyUSB0 \
  baudrate:=115200
```

## Mock stdin Test

```bash
printf '%s\n' \
'{"connector_id":"connector_base","continuity":true,"resistance_ohm":0.18,"contact_force_n":3.2}' \
| ros2 run lcosr_hardware_bridge conductivity_serial_bridge_node \
    --ros-args -p allow_mock_stdin:=true
```

## Serial JSON Format

Each serial line should be one JSON object:

```json
{
  "connector_id": "connector_base",
  "continuity": true,
  "resistance_ohm": 0.18,
  "contact_force_n": 3.2,
  "voltage_v": 3.28,
  "source": "serial_conductivity"
}
```

## End-to-End V4G

```bash
rm -f ~/.lcosr/memory.db
ros2 launch lcosr_bringup sim_two_robots.launch.py
ros2 launch lcosr_bringup lcosr_v4g_serial_conductivity_mission.launch.py \
  port:=/dev/ttyUSB0 \
  baudrate:=115200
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

## Troubleshooting

- If no serial data is received, confirm the port exists with `ls /dev/ttyUSB*`.
- If JSON arrives but is rejected, check `/lcosr/blackbox/event` for
  `conductivity_parse_error`.
- If quality stays failed, confirm `connector_base` exists in EW-CMF and the
  evidence values satisfy the V4F rules.
