# lcosr_perception

Low-cost visual tag perception for LCOS-R V2. The package subscribes to
`/camera/image_raw`, detects OpenCV ArUco tags, maps tag IDs to LCOS-R object
IDs, and publishes `lcosr_interfaces/msg/ObjectEvidence` on
`/lcosr/perception/object_evidence`.

V2.5 also publishes an annotated debug image on
`/lcosr/perception/debug_image`. The debug image shows ArUco marker borders and
near-marker text for `tag_id`, `object_id`, `object_type`, and `confidence`.
When no tag is detected, it republishes the camera image with `No tag detected`
in the upper-left corner.

## Run

```bash
source ~/lcosr_ws/install/setup.bash
ros2 launch lcosr_perception perception.launch.py
```

Launch with explicit parameters:

```bash
ros2 launch lcosr_perception perception.launch.py \
  image_topic:=/camera/image_raw \
  debug_image_topic:=/lcosr/perception/debug_image \
  source_robot:=robot_a \
  source_sensor:=camera
```

## Camera Smoke Test

```bash
ros2 topic list | grep /camera/image_raw
ros2 topic hz /camera/image_raw
ros2 topic echo /lcosr/perception/object_evidence --once
```

## Debug Image

Open the raw camera stream:

```bash
rqt_image_view /camera/image_raw
```

Open the annotated debug stream:

```bash
rqt_image_view /lcosr/perception/debug_image
```

## Gazebo Sim Camera

Subscribe to the V3.1 Gazebo Classic camera from `robot_a`:

```bash
ros2 launch lcosr_perception perception.launch.py \
  image_topic:=/robot_a/camera/image_raw \
  debug_image_topic:=/lcosr/perception/debug_image \
  source_robot:=robot_a \
  source_sensor:=sim_camera
```

For V3.1B, the Gazebo world includes an `aruco_board` model using `aruco_4.png`.
When detection succeeds, the expected evidence is `connector_base` with
`object_type=connector`.

## Test Steps

1. Start the camera driver and confirm `/camera/image_raw` is publishing:

```bash
ros2 topic hz /camera/image_raw
```

2. Start the perception node:

```bash
ros2 launch lcosr_perception perception.launch.py
```

3. Open raw and debug image viewers:

```bash
rqt_image_view /camera/image_raw
rqt_image_view /lcosr/perception/debug_image
```

4. Show an ArUco tag from the mapping below to the camera.

5. Echo detected object evidence:

```bash
ros2 topic echo /lcosr/perception/object_evidence --once
```

For V3.1 Gazebo validation:

```bash
ros2 topic hz /robot_a/camera/image_raw
rqt_image_view /robot_a/camera/image_raw
rqt_image_view /lcosr/perception/debug_image
```

## Print Tags

The default mapping uses OpenCV `DICT_4X4_50` IDs 1-5:

| Tag ID | Object ID | Type |
| --- | --- | --- |
| 1 | truss_01 | truss |
| 2 | cable_01 | cable |
| 3 | connector_plug | connector |
| 4 | connector_base | connector |
| 5 | anchor_point | anchor |

Generate printable tags with OpenCV:

```bash
python3 - <<'PY'
import cv2
aruco = cv2.aruco
dictionary = aruco.getPredefinedDictionary(aruco.DICT_4X4_50)
for tag_id in range(1, 6):
    image = aruco.generateImageMarker(dictionary, tag_id, 600)
    cv2.imwrite(f'aruco_tag_{tag_id}.png', image)
PY
```
