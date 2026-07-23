# lcosr_slam

LCOS-R 的 `lcosr_slam` 包负责 `robot_a` 的 SLAM、探索式建图辅助层和 V5B
前置地图资产。

> 本次新增的是 **V5A-D**，不是 V5B / V5C。
>
> - **V5A-D**：更真实的月面 world + frontier explorer + 更好的 SLAM 演示效果
> - **V5B**：后续 `robot_a` Nav2 单车导航
> - **V5C**：后续双车共享地图导航

当前保留并继续支持：

- `robot_a_slam.launch.py`：V5A 单车 SLAM
- `robot_a_mapping_patrol.launch.py`：V5A-C 固定巡航建图
- `robot_a_nav2.launch.py`：V5B Nav2 入口
- `robot_a_explore_slam.launch.py`：**V5A-D frontier 探索建图入口**

## Build

```bash
cd ~/lcosr_ws
source /opt/ros/humble/setup.bash
colcon build --symlink-install
source install/setup.bash
```

## V5A-D Explore SLAM

启动 `slam_toolbox` + frontier explorer：

```bash
ros2 launch lcosr_slam robot_a_explore_slam.launch.py \
  rviz:=false \
  use_sim_time:=true
```

带 RViz：

```bash
ros2 launch lcosr_slam robot_a_explore_slam.launch.py \
  rviz:=true \
  use_sim_time:=true
```

默认配置文件：

- `config/slam_toolbox_robot_a.yaml`
- `config/frontier_explorer_robot_a.yaml`
- `rviz/explore_mapping.rviz`

## 一键 V5A-D Bringup

```bash
ros2 launch lcosr_bringup lcosr_v5a_d_lunar_explore_mapping.launch.py \
  world_name:=lunar_exploration \
  gui:=false \
  rviz:=false
```

该入口会启动：

1. Gazebo Classic
2. `lunar_exploration.world`
3. `robot_a` / `robot_b`
4. `robot_a` 的 `slam_toolbox`
5. `robot_a` 的 `frontier_explorer_node`
6. 可选 RViz

不会启动：

- V4F mission
- `task_manager`
- `role_manager`
- `simple_waypoint_controller`
- `mapping_patrol_node`
- AMCL / 完整 Nav2

## RViz 显示

`explore_mapping.rviz` 默认显示：

- `/map`
- `/robot_a/scan`
- TF
- `RobotModel`
- `/robot_a/odom`
- `/lcosr/slam/frontiers`
- `/lcosr/slam/current_exploration_goal`

`Fixed Frame` 为 `map`，并默认关闭 Grid。

## 关键 Topic

```bash
ros2 topic list | grep -E "map|scan|exploration|frontier"
```

应至少看到：

- `/map`
- `/robot_a/scan`
- `/lcosr/slam/exploration_status`
- `/lcosr/slam/frontiers`
- `/lcosr/slam/current_exploration_goal`

查看地图：

```bash
ros2 topic echo /map --once | head -20
```

查看探索状态 JSON：

```bash
ros2 topic echo /lcosr/slam/exploration_status --once
```

状态可能包括：

- `WAITING_FOR_MAP`
- `WAITING_FOR_ODOM`
- `EXPLORING`
- `AVOIDING_OBSTACLE`
- `NO_FRONTIER`
- `STUCK`
- `TIMEOUT`
- `COMPLETED`
- `FAILED`

## 地图保存

V5A-D 不会在 explorer 内部强制调用 `map_saver`。手动保存：

```bash
ros2 run nav2_map_server map_saver_cli \
  -f ~/lcosr_ws/src/lcosr_slam/maps/lunar_exploration
```

期望输出：

```text
~/lcosr_ws/src/lcosr_slam/maps/lunar_exploration.yaml
~/lcosr_ws/src/lcosr_slam/maps/lunar_exploration.pgm
```

`maps/.gitkeep` 已保留，便于后续保存地图资产。

## V5A / V5A-C 兼容保留

V5A/V5A-C 入口没有删除：

```bash
ros2 launch lcosr_bringup lcosr_v5a_robot_a_slam_demo.launch.py
ros2 launch lcosr_slam robot_a_mapping_patrol.launch.py
```

但 **不要** 与 V5A-D 同时运行，因为它们都会竞争 `/robot_a/cmd_vel` 或 map
构建流程。

## Headless Smoke Test

```bash
cd ~/lcosr_ws
source /opt/ros/humble/setup.bash
colcon build --symlink-install
source install/setup.bash

ros2 launch lcosr_bringup lcosr_v5a_d_lunar_explore_mapping.launch.py \
  world_name:=lunar_exploration \
  gui:=false \
  rviz:=false
```

另开终端检查：

```bash
ros2 topic list | grep -E "map|scan|exploration|frontier"
ros2 topic echo /lcosr/slam/exploration_status --once
ros2 topic echo /map --once
```

## 常见错误排查

- `/map` 没有出现：确认 `slam_toolbox` 正在运行，且 `/robot_a/scan` 有数据。
- `WAITING_FOR_MAP` 一直不变：先检查 Gazebo 是否启动成功，再检查 scan/TF。
- `WAITING_FOR_ODOM` 一直不变：检查 `robot_a` 是否成功 spawn，确认 `/robot_a/odom` 有数据。
- `NO_FRONTIER` 很早出现：通常是地图初期尚未扩展，或环境中未知区域与自由边界不明显；可先手动转动车体确认 scan 和 map 正常。
- `STUCK`：通常是机器人卡在岩石或坡面边缘；可减小高度图起伏或调低障碍阈值后重试。
- `TIMEOUT`：当前默认最大探索时间是 180 秒，可在 `frontier_explorer_robot_a.yaml` 调大。
- RViz 报 `Message Filter dropping`：检查 `use_sim_time:=true` 是否同时传给 Gazebo、SLAM、RViz 和 explorer。
- 保存地图失败：确认当前 shell 已 `source install/setup.bash`，并且 `nav2_map_server` 已安装。
