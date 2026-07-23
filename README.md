# LCOS-R — 月面多机器人自愈协同施工操作系统

**Lunar Construction Operating System for Self-Healing Multi-Robot Cooperation**

LCOS-R 当前已完成十段能力闭环：

- V1：`memory`、`task_manager`、`quality_gate`、`blackbox`
- V2/V2.5：ArUco 感知、`ObjectEvidence` 发布、debug image 可视化
- V3：双车差速底盘、多机器人 namespace、Gazebo Classic 场景
- V3.1：Gazebo 仿真相机接入 V2.5 感知链路
- V3.1B：Gazebo ArUco 标识板驱动 `ObjectEvidence -> Affordance -> EW-CMF`
- V3.5：任务阶段驱动的双车角色流体化分配
- V4A：双车低速 waypoint 点到点运动控制
- V4B：任务阶段驱动 goal dispatch，连接角色分配与 waypoint 控制
- V4C：确定性任务场景编排，等待运动到位后再推进下一阶段
- V4D：基于 EW-CMF 证据门控的任务编排
- V4E：基于 QualityGateStatus 的质量门控任务编排
- V4F：基于导通证据桥的自动质量放行
- V4G：面向 Arduino / ESP32 / STM32 的真实串口导通桥接
- V4F-Vis：Gazebo 场景美化、RViz2 任务标注和演示可视化
- V5A：`robot_a` 基于 `slam_toolbox` 的单车 SLAM 建图演示
- V5A-B：Gazebo + SLAM + 可选 RViz 的一键 bringup 入口
- V5A-C：固定安全巡航建图和地图保存验收辅助层
- V5A-D：真实月面探索 world、frontier 探索式 SLAM 建图增强和 V5B 前置地图资产
- Stability-1：SQLite WAL/只读读取、Quality Gate 失败可观测性、Blackbox run_id 报告、V5A `use_sim_time` 透传
- V5B：`robot_a` 基于已保存地图、AMCL 和 Nav2 的单车导航最小闭环

## V3 源码树

```text
lcosr_ws/
├── README.md
├── docs/
│   ├── architecture.md
│   ├── interfaces.md
│   ├── runbook.md
│   └── setup.md
└── src/
    ├── lcosr_affordance/
    ├── lcosr_blackbox/
    ├── lcosr_bringup/
    │   └── launch/
    │       ├── display_two_robots.launch.py
    │       ├── lcosr_core.launch.py
    │       ├── lcosr_v2_perception.launch.py
    │       ├── lcosr_v4b_role_motion.launch.py
    │       ├── lcosr_v5a_robot_a_slam_demo.launch.py
    │       └── sim_two_robots.launch.py
    ├── lcosr_description/
    │   ├── launch/display_two_robots.launch.py
    │   ├── rviz/display.rviz
    │   └── urdf/lcosr_diff_drive.urdf.xacro
    ├── lcosr_interfaces/
    ├── lcosr_memory/
    ├── lcosr_motion/
    ├── lcosr_mission/
    ├── lcosr_multi_robot/
    ├── lcosr_perception/
    ├── lcosr_quality_gate/
    ├── lcosr_slam/
    ├── lcosr_sim/
    │   ├── launch/gazebo_two_robots.launch.py
    │   └── worlds/simple_lunar_yard.world
    ├── lcosr_task_manager/
    └── lcosr_visualization/
```

## V3 功能

- 双车低成本差速底盘：`robot_a`、`robot_b`
- 独立 namespace：
  - `/robot_a/cmd_vel`
  - `/robot_a/odom`
  - `/robot_a/scan`
  - `/robot_b/cmd_vel`
  - `/robot_b/odom`
  - `/robot_b/scan`
- 双车独立 TF frame 前缀：
  - `robot_a_base_link`
  - `robot_b_base_link`
- Gazebo Classic 差速驱动和 2D lidar
- Gazebo Classic RGB 相机
- RViz2 双车显示

## V3.2 Actuation Smoke

目标：确认 Gazebo diff-drive 执行层真正订阅 `/robot_a/cmd_vel`、`/robot_b/cmd_vel`，并驱动 odom 位置变化。

1. 启动双车仿真：

```bash
ros2 launch lcosr_bringup sim_two_robots.launch.py
```

2. 检查 `cmd_vel` 订阅者：

```bash
ros2 topic info -v /robot_a/cmd_vel
ros2 topic info -v /robot_b/cmd_vel
```

3. 记录初始 odom：

```bash
ros2 topic echo /robot_a/odom --once
ros2 topic echo /robot_b/odom --once
```

4. 连续发布 3-5 秒速度指令：

```bash
ros2 topic pub /robot_a/cmd_vel geometry_msgs/msg/Twist \
"{linear: {x: 0.2}, angular: {z: 0.0}}" -r 10

ros2 topic pub /robot_b/cmd_vel geometry_msgs/msg/Twist \
"{linear: {x: 0.2}, angular: {z: 0.0}}" -r 10
```

5. 再次读取 odom：

```bash
ros2 topic echo /robot_a/odom --once
ros2 topic echo /robot_b/odom --once
```

6. 验收判断：

- `/robot_a/cmd_vel` subscription count >= 1
- `/robot_b/cmd_vel` subscription count >= 1
- `robot_a` 的 `x/y` 相比初值发生变化
- `robot_b` 的 `x/y` 相比初值发生变化

## V3.1 说明

- `robot_a` 和 `robot_b` 都预留 Gazebo 相机结构
- 当前优先验证 `robot_a`：
  - `/robot_a/camera/image_raw`
  - `/robot_a/camera/camera_info`
- `simple_lunar_yard.world` 中加入了 `tag_board_placeholder`
- 当前版本是 V3.1A：先验证 image topic 与 perception 订阅链路
- 后续 V3.1B 可以把白板替换为真实 ArUco 贴图板

## V3.1B 说明

- `lcosr_sim/scripts/generate_aruco_markers.py` 生成 `aruco_1.png` 到 `aruco_5.png`
- Gazebo 模型 `aruco_board` 默认使用 `aruco_4.png`
- `tag id 4 -> connector_base, type=connector`
- affordance 输出应包含 `insert, inspect`
- 如果 Gazebo 渲染导致识别不稳定，可用 `/lcosr/test/aruco_image` 做保底链路验证

## V3.5 说明

- 新增 `lcosr_multi_robot` 包
- `role_manager_node` 订阅 `/lcosr/task/status`
- 根据 YAML 规则发布 `/lcosr/role_assignment`
- 同时发布 `event_type=role_assigned` 到 `/lcosr/blackbox/event`
- `mission_report.json` 中新增 `role_assignments`

## V4A 说明

- 新增 `lcosr_motion` 包
- `simple_waypoint_controller` 同时控制 `robot_a` 和 `robot_b`
- 订阅：
  - `/{robot_id}/odom`
  - `/lcosr/{robot_id}/goal_pose`
- 发布：
  - `/{robot_id}/cmd_vel`
  - `/lcosr/motion/status`
  - `/lcosr/blackbox/event`
- 不使用 Nav2、SLAM、MoveIt2、机械臂

## V4B 说明

- 新增 `role_goal_dispatcher_node`
- 订阅 `/lcosr/task/status`
- 可选记录 `/lcosr/role_assignment`
- 根据 `role_goal_rules.yaml` 自动发布：
  - `/lcosr/robot_a/goal_pose`
  - `/lcosr/robot_b/goal_pose`
- 发布 `event_type=goal_dispatched` 到 `/lcosr/blackbox/event`
- 与 V4A `simple_waypoint_controller` 连接，实现 `task_state -> role -> goal -> cmd_vel`

## V4C 说明

- 新增 `lcosr_mission` 包
- `scenario_runner_node` 按固定 YAML 场景顺序发布 `/lcosr/task/status`
- 对运动相关阶段，等待 `/lcosr/motion/status` 中指定机器人上报 `REACHED`
- 发布 blackbox 事件：
  - `scenario_started`
  - `task_stage`
  - `scenario_stage_complete`
  - `scenario_stage_timeout`
  - `scenario_complete`
- V4C bringup 不启动 `task_manager_node`，避免 `RecoverIfFailed` 被 `MissionReport/Complete` 抢节奏

## V4D 说明

- 复用 `lcosr_mission/scenario_runner_node`
- 新增 evidence-gated scenario 文件 `demo_scenario_evidence_gated.yaml`
- stage 支持：
  - `wait_for_memory_count`
  - `wait_for_objects`
  - `require_objects`
- 直接读取当前用户 `Path.home() / ".lcosr" / "memory.db"` 作为 EW-CMF SQLite
- 当 memory gate 通过时发布：
  - `event_type=memory_gate_passed`
- 当 memory gate 超时时发布：
  - `event_type=scenario_stage_timeout`
- 当 memory db 不存在或对象尚未写入时，runner 保持等待而不崩溃
- `memory_node` 使用 SQLite WAL 和 busy timeout 增强并发稳定性；mission/quality reader 使用只读连接读取 EW-CMF

## V4E 说明

- 继续复用 `lcosr_mission/scenario_runner_node`
- 新增 quality-gated scenario 文件 `demo_scenario_quality_gated.yaml`
- stage 新增支持：
  - `wait_for_quality_gates`
- 订阅 `/lcosr/quality_gate/status`
- 当 `InsertionVerified` 尚未通过时，`ConductivityCheck` 保持等待
- 当 quality gate 通过时发布：
  - `event_type=quality_gate_passed`
- 当 quality gate 明确失败时发布：
  - `event_type=quality_gate_failed`
  - `severity=warn`
  - description 包含失败原因、score 和 threshold
- 当 quality gate 超时时发布：
  - `event_type=scenario_stage_timeout`
- 本批稳定性更新只增强 failed/waiting 可观测性，不改变 V4E/V4F stage 推进语义
- V4E bringup 将 `quality_gate_node` 切到手动模式，配合
  `quality_test_publisher` 做稳定验收

## V4F 说明

- 在 `lcosr_quality_gate` 中新增：
  - `conductivity_simulator_node`
  - `insertion_quality_evaluator_node`
- 新增 `/lcosr/conductivity/status`，内容为 JSON 导通证据
- `insertion_quality_evaluator_node` 读取：
  - `Path.home() / ".lcosr" / "memory.db"`
  - `config/quality_rules.yaml`
- 当 `connector_base` 在 EW-CMF 中存在，且导通证据满足规则时，
  自动发布 `InsertionVerified`
- V4F 主链路不再依赖 `quality_test_publisher`
- 由于 `QualityGateStatus.msg` 不可改，V4F 使用以下映射：
  - `status` => `passed` / `failed`
  - `measured_value` => `score`
  - `required_threshold` => `pass_score`
  - `failure_reason` => reason 文本
- `fail_mode:=true` 时可验证 `quality_gate_failed` 事件和 Blackbox 报告中的失败复盘

## V4G 说明

- 新增 `lcosr_hardware_bridge` 包
- `conductivity_serial_bridge_node` 负责读取真实串口 JSON
- 输出仍保持为 `/lcosr/conductivity/status`
- `insertion_quality_evaluator_node` 无需改 topic，继续复用 V4F 逻辑
- `conductivity_simulator_node` 仍保留为软件 fallback
- V4G bringup 不启动：
  - `conductivity_simulator_node`
  - `quality_gate_node`

## V4F-Vis 说明

- 新增 `enhanced_lunar_yard.world`
- `sim_two_robots.launch.py` 支持：
  - `world_name:=simple_lunar_yard/enhanced_lunar_yard`
  - `gui:=true/false`
- 新增 `lcosr_visualization` 包
- `mission_marker_node` 发布：
  - `/lcosr/visualization/mission_markers`
- RViz2 配置显示：
  - TF
  - RobotModel
  - `/robot_a/scan`
  - `/robot_b/scan`

## V5A / V5A-B 说明

- 新增 `lcosr_slam` 包
- `robot_a_slam.launch.py` 启动 `slam_toolbox` 的
  `async_slam_toolbox_node`
- 订阅：
  - `/robot_a/scan`
- 发布：
  - `/map`
- V5A-B 在 `lcosr_bringup` 中新增一键入口：
  - `lcosr_v5a_robot_a_slam_demo.launch.py`
- 默认行为：
  - 启动 `enhanced_lunar_yard`
  - 启动 Gazebo GUI
  - 启动 `robot_a` SLAM
  - 在 `rviz:=true` 时启动 RViz2

### V5A-B 一键启动

```bash
ros2 launch lcosr_bringup lcosr_v5a_robot_a_slam_demo.launch.py
```

可选参数：

```bash
ros2 launch lcosr_bringup lcosr_v5a_robot_a_slam_demo.launch.py \
  world_name:=enhanced_lunar_yard \
  gui:=true \
  rviz:=true \
  use_sim_time:=true
```

### Teleop

```bash
ros2 run teleop_twist_keyboard teleop_twist_keyboard \
  --ros-args -r /cmd_vel:=/robot_a/cmd_vel
```

### 检查命令

```bash
ros2 topic hz /robot_a/scan
ros2 topic echo /map --once
ros2 param get /robot_a/robot_state_publisher use_sim_time
ros2 param get /async_slam_toolbox_node use_sim_time
ros2 run tf2_tools view_frames
```

### 保存地图

```bash
ros2 run nav2_map_server map_saver_cli \
  -f ~/lcosr_ws/src/lcosr_slam/maps/enhanced_lunar_yard
```

## Stability-1 系统稳定性更新

- 详细报告见 `docs/system_stability_report.md`
- EW-CMF SQLite writer 使用 WAL 和 busy timeout，reader 使用只读 URI 连接
- `scenario_runner_node` 明确区分 `quality_gate_waiting` 与 `quality_gate_failed`
- `blackbox_node` 增加 `run_id`、`report_dir` 和 run 子目录报告，同时保留 legacy 文件
- V5A Gazebo/SLAM/RViz launch 支持统一 `use_sim_time:=true/false`
- 本批更新不修改消息接口，不引入 Nav2，不改变 V4F 主线推进语义

## V5A-C 说明

- 在 `lcosr_slam` 中新增 `mapping_patrol_node`
- 订阅：
  - `/robot_a/odom`
- 发布：
  - `/robot_a/cmd_vel`
  - `/lcosr/slam/mapping_status`
- 采用固定巡航动作序列辅助 `slam_toolbox` 覆盖更多区域
- 不使用 Nav2，不修改 `lcosr_motion` 控制逻辑

### V5A-C 自动巡航建图流程

1. 启动一键 SLAM：

```bash
ros2 launch lcosr_bringup lcosr_v5a_robot_a_slam_demo.launch.py \
  world_name:=enhanced_lunar_yard \
  gui:=true \
  rviz:=true
```

2. 启动自动巡航：

```bash
ros2 launch lcosr_slam robot_a_mapping_patrol.launch.py
```

3. 查看状态：

```bash
ros2 topic echo /lcosr/slam/mapping_status
```

4. 查看地图：

```bash
ros2 topic echo /map --once
```

5. 保存地图：

```bash
ros2 run nav2_map_server map_saver_cli \
  -f ~/lcosr_ws/src/lcosr_slam/maps/enhanced_lunar_yard
```

## V5A-D 说明

- V5A-D 是 **V5B 之前** 的建图增强层，不是新的主线 Nav2 版本
- 目标：提供更真实的 `lunar_exploration.world`、frontier 探索式建图和更好的 RViz 展示
- 保持双车架构：`robot_a` 负责 `slam_toolbox + frontier_explorer_node`，`robot_b` 只 spawn 不探索
- 不修改 `lcosr_mission`、`lcosr_multi_robot`、`lcosr_memory`、`lcosr_quality_gate`、`lcosr_blackbox` 主逻辑
- 不启动 V4F mission，不启动 `simple_waypoint_controller`，不强行接入完整 Nav2
- **V5B** 仍然是后续 `robot_a` Nav2 单车导航
- **V5C** 仍然保留给后续双车共享地图导航

### V5A-D 高度图生成

```bash
cd ~/lcosr_ws
python3 src/lcosr_sim/scripts/generate_lunar_heightmap.py
ls -lh src/lcosr_sim/materials/textures/lunar_heightmap.png
```

### V5A-D 一键探索建图

```bash
ros2 launch lcosr_bringup lcosr_v5a_d_lunar_explore_mapping.launch.py \
  world_name:=lunar_exploration \
  gui:=false \
  rviz:=false
```

### V5A-D 关键检查

```bash
ros2 topic list | grep -E "map|scan|exploration|frontier"
ros2 topic echo /map --once | head -20
ros2 topic echo /lcosr/slam/exploration_status --once
```

### V5A-D 保存地图

```bash
ros2 run nav2_map_server map_saver_cli \
  -f ~/lcosr_ws/src/lcosr_slam/maps/lunar_exploration
```

### V5A-D 常见排查

- heightmap 找不到：先重新生成 `lunar_heightmap.png`，再 build 并 `source install/setup.bash`
- `WAITING_FOR_MAP`：先确认 Gazebo、`slam_toolbox` 和 `/robot_a/scan` 是否正常
- `WAITING_FOR_ODOM`：确认 `robot_a` spawn 成功并持续发布 `/robot_a/odom`
- `NO_FRONTIER`：通常是地图初期未知边界不足，或机器人前方被障碍遮挡后未形成足够 frontier
- `STUCK`：说明车体在岩石或坑沿附近进展不足，应降低高度图起伏或调整参数后重试

## V5B 说明

- 在 `lcosr_slam` 中新增 robot_a Nav2 参数、launch 和 RViz 配置
- 在 `lcosr_bringup` 中新增一键入口：
  - `lcosr_v5b_robot_a_nav2_demo.launch.py`
- V5B 使用已保存地图 + AMCL + Nav2，不启动 SLAM Toolbox mapping
- V5B 控制 `/robot_a/cmd_vel`，不要同时启动：
  - `robot_a_mapping_patrol.launch.py`
  - `simple_waypoint_controller`
  - V4B/V4C/V4D/V4E/V4F mission demos
- 地图文件需要先由 V5A-C 生成：
  - `~/lcosr_ws/src/lcosr_slam/maps/enhanced_lunar_yard.yaml`
  - `~/lcosr_ws/src/lcosr_slam/maps/enhanced_lunar_yard.pgm`

### V5B 一键启动

```bash
ros2 launch lcosr_bringup lcosr_v5b_robot_a_nav2_demo.launch.py \
  map:=$HOME/lcosr_ws/src/lcosr_slam/maps/enhanced_lunar_yard.yaml \
  world_name:=enhanced_lunar_yard \
  gui:=true \
  rviz:=true \
  use_sim_time:=true
```

### V5B 验收检查

```bash
ros2 node list
ros2 lifecycle get /map_server
ros2 lifecycle get /amcl
ros2 lifecycle get /planner_server
ros2 lifecycle get /controller_server
ros2 lifecycle get /bt_navigator
ros2 run tf2_ros tf2_echo map robot_a_base_link
ros2 topic info -v /robot_a/cmd_vel
```

RViz 中先用 `2D Pose Estimate` 初始化位姿，再用 `Nav2 Goal` 发送目标。

  - `/lcosr/visualization/mission_markers`
  - 可选 `/lcosr/perception/debug_image`
- 不改变主线任务逻辑、运动控制或质量门控逻辑

## 构建

```bash
cd ~/lcosr_ws
source /opt/ros/humble/setup.bash
colcon build --symlink-install
source install/setup.bash
```

## 启动命令

V1 核心闭环：

```bash
ros2 launch lcosr_bringup lcosr_core.launch.py
```

V2/V2.5 感知链路：

```bash
ros2 launch lcosr_bringup lcosr_v2_perception.launch.py
```

V3 RViz 双车显示：

```bash
ros2 launch lcosr_bringup display_two_robots.launch.py
```

V3 Gazebo 双车仿真：

```bash
ros2 launch lcosr_bringup sim_two_robots.launch.py
```

V4F-Vis 增强 Gazebo 场景：

```bash
ros2 launch lcosr_bringup sim_two_robots.launch.py \
  world_name:=enhanced_lunar_yard \
  gui:=true
```

V3.1 感知联调：

```bash
ros2 launch lcosr_perception perception.launch.py \
  image_topic:=/robot_a/camera/image_raw \
  debug_image_topic:=/lcosr/perception/debug_image \
  source_robot:=robot_a \
  source_sensor:=sim_camera
```

V3.1B 生成 ArUco PNG：

```bash
python3 src/lcosr_sim/scripts/generate_aruco_markers.py
```

V3.5 角色分配闭环：

```bash
ros2 launch lcosr_bringup lcosr_v3_5_roles.launch.py
```

V4A waypoint 控制：

```bash
ros2 launch lcosr_motion simple_motion.launch.py
```

V4B 角色驱动运动闭环：

```bash
ros2 launch lcosr_bringup lcosr_v4b_role_motion.launch.py
```

V4C 确定性演示编排：

```bash
ros2 launch lcosr_bringup lcosr_v4c_demo_mission.launch.py
```

V4D 证据门控演示编排：

```bash
ros2 launch lcosr_bringup lcosr_v4d_evidence_mission.launch.py
```

V4E 质量门控演示编排：

```bash
ros2 launch lcosr_bringup lcosr_v4e_quality_mission.launch.py
```

V4F 导通证据质量编排：

```bash
ros2 launch lcosr_bringup lcosr_v4f_conductivity_quality_mission.launch.py
```

V4G 串口导通质量编排：

```bash
ros2 launch lcosr_bringup lcosr_v4g_serial_conductivity_mission.launch.py \
  port:=/dev/ttyUSB0 \
  baudrate:=115200
```

V4F-Vis 可选 RViz 可视化：

```bash
ros2 launch lcosr_bringup lcosr_v4f_visualization.launch.py
```

Gazebo 双车仍单独启动：

```bash
ros2 launch lcosr_bringup sim_two_robots.launch.py
```

## V4C 演示验收流程

1. 构建：

```bash
cd ~/lcosr_ws
source /opt/ros/humble/setup.bash
colcon build --symlink-install
source install/setup.bash
```

2. 启动 Gazebo 双车：

```bash
ros2 launch lcosr_bringup sim_two_robots.launch.py
```

3. 启动 V4C 编排链路：

```bash
ros2 launch lcosr_bringup lcosr_v4c_demo_mission.launch.py
```

4. 观察系统状态：

```bash
ros2 topic echo /lcosr/task/status
ros2 topic echo /lcosr/role_assignment
ros2 topic echo /lcosr/motion/status
ros2 topic echo /lcosr/blackbox/event
cat ~/.lcosr/reports/mission_report.json
```

5. 期望顺序：

- `DetectObjects`
- `BuildMemory`
- `AssignRoles`
- `InsertCable`
- `RecoverIfFailed`
- `InsertCable`
- `ConductivityCheck`
- `MissionReport`
- `Complete`

6. 核心判定：

- 第一段 `InsertCable` 必须等待 `robot_a` 和 `robot_b` 都 `REACHED`
- `RecoverIfFailed` 必须等待 `robot_b` 到达 `inspect_pose` 并 `REACHED`
- 第二段 `InsertCable` 必须再次等待 `robot_a` 和 `robot_b` 都 `REACHED`
- 不再出现 `MissionReport/Complete` 抢 `RecoverIfFailed` 节奏
- `mission_report.json` 中应同时看到场景事件、角色事件和运动事件

## V4D Evidence-Gated 验收流程

1. 清理 memory db：

```bash
rm -f ~/.lcosr/memory.db
```

2. 启动 Gazebo 双车：

```bash
ros2 launch lcosr_bringup sim_two_robots.launch.py
```

3. 启动 V4D 编排链路：

```bash
ros2 launch lcosr_bringup lcosr_v4d_evidence_mission.launch.py
```

4. 启动 fallback image 与感知链路：

```bash
ros2 run lcosr_sim aruco_test_image_publisher
ros2 launch lcosr_perception perception.launch.py \
  image_topic:=/lcosr/test/aruco_image \
  debug_image_topic:=/lcosr/perception/debug_image \
  source_robot:=robot_a \
  source_sensor:=test_image
ros2 launch lcosr_affordance affordance.launch.py
```

5. 查询 EW-CMF 和记忆门控：

```bash
sqlite3 ~/.lcosr/memory.db \
  "select id, object_type, affordances, risk_level, status from objects;"
ros2 topic echo /lcosr/task/status
ros2 topic echo /lcosr/motion/status
ros2 topic echo /lcosr/blackbox/event
cat ~/.lcosr/reports/mission_report.json
```

6. 核心判定：

- memory 为空时 scenario 不进入 `InsertCable`
- `connector_base` 写入 EW-CMF 后，出现 `memory_gate_passed`
- scenario 自动推进到 `InsertCable`
- `robot_a` / `robot_b` 到位后继续推进
- `RecoverIfFailed` 阶段 `robot_b` 到 `inspect_pose` 并 `REACHED`
- `mission_report.json` 中应能看到 evidence-gated flow

## V4E Quality-Gated 验收流程

1. 清理 memory db：

```bash
rm -f ~/.lcosr/memory.db
```

2. 启动 Gazebo 双车：

```bash
ros2 launch lcosr_bringup sim_two_robots.launch.py
```

3. 启动 V4E 编排链路：

```bash
ros2 launch lcosr_bringup lcosr_v4e_quality_mission.launch.py
```

4. 启动 fallback image 与感知链路：

```bash
ros2 run lcosr_sim aruco_test_image_publisher
ros2 launch lcosr_perception perception.launch.py \
  image_topic:=/lcosr/test/aruco_image \
  debug_image_topic:=/lcosr/perception/debug_image \
  source_robot:=robot_a \
  source_sensor:=test_image
ros2 launch lcosr_affordance affordance.launch.py
```

5. 观察系统进入 `ConductivityCheck` 后等待质量门控：

```bash
ros2 topic echo /lcosr/task/status
ros2 topic echo /lcosr/quality_gate/status
ros2 topic echo /lcosr/blackbox/event
```

6. 手动发布质量通过：

```bash
ros2 run lcosr_quality_gate quality_test_publisher \
  --gate InsertionVerified \
  --passed true \
  --score 0.95
```

7. 查询 mission report：

```bash
sqlite3 ~/.lcosr/memory.db \
  "select id, object_type, affordances, risk_level, status from objects;"
cat ~/.lcosr/reports/mission_report.json
```

8. 核心判定：

- memory 为空时 scenario 不进入 `InsertCable`
- `connector_base` 写入 EW-CMF 后，出现 `memory_gate_passed`
- 第一段 `InsertCable` 中 `robot_a` / `robot_b` 都 `REACHED`
- `RecoverIfFailed` 阶段 `robot_b` 到 `inspect_pose` 并 `REACHED`
- `ConductivityCheck` 阶段未收到 `InsertionVerified` 时不进入 `MissionReport`
- 收到 `InsertionVerified passed=true` 后出现 `quality_gate_passed`
- scenario 再推进到 `MissionReport` 和 `Complete`
- `mission_report.json` 中应能看到 evidence + quality gated flow

## V4F Conductivity Evidence Bridge 验收流程

1. 清理 memory db：

```bash
rm -f ~/.lcosr/memory.db
```

2. 启动 Gazebo 双车：

```bash
ros2 launch lcosr_bringup sim_two_robots.launch.py
```

3. 启动 V4F 主链路：

```bash
ros2 launch lcosr_bringup lcosr_v4f_conductivity_quality_mission.launch.py
```

4. 启动 fallback image 与感知链路：

```bash
ros2 run lcosr_sim aruco_test_image_publisher
ros2 launch lcosr_perception perception.launch.py \
  image_topic:=/lcosr/test/aruco_image \
  debug_image_topic:=/lcosr/perception/debug_image \
  source_robot:=robot_a \
  source_sensor:=test_image
ros2 launch lcosr_affordance affordance.launch.py
```

5. 观察导通与质量门控：

```bash
ros2 topic echo /lcosr/conductivity/status
ros2 topic echo /lcosr/quality_gate/status
ros2 topic echo /lcosr/task/status
ros2 topic echo /lcosr/blackbox/event
cat ~/.lcosr/reports/mission_report.json
```

6. 失败路径验证：

```bash
ros2 launch lcosr_bringup lcosr_v4f_conductivity_quality_mission.launch.py \
  fail_mode:=true
```

7. 核心判定：

- memory 为空时 scenario 不进入 `InsertCable`
- `connector_base` 写入 EW-CMF 后进入 `InsertCable`
- `robot_a` / `robot_b` 在 `InsertCable` 阶段 `REACHED`
- `RecoverIfFailed` 阶段 `robot_b` 到 `inspect_pose` 并 `REACHED`
- `ConductivityCheck` 阶段自动发布 `/lcosr/conductivity/status`
- evaluator 自动发布 `InsertionVerified`
- 不再需要 `quality_test_publisher` 手动放行
- `fail_mode=true` 时 `InsertionVerified` 保持 `failed`，scenario 不进入 `MissionReport`
- `mission_report.json` 中应能看到 evidence + conductivity + quality gated flow

## V4G Real Conductivity Adapter 验收流程

1. Mock stdin 测试：

```bash
printf '%s\n' \
'{"connector_id":"connector_base","continuity":true,"resistance_ohm":0.18,"contact_force_n":3.2}' \
| ros2 run lcosr_hardware_bridge conductivity_serial_bridge_node \
    --ros-args -p allow_mock_stdin:=true
```

2. 串口 bridge 单独测试：

```bash
ros2 launch lcosr_hardware_bridge conductivity_serial_bridge.launch.py \
  port:=/dev/ttyUSB0 \
  baudrate:=115200
```

3. 端到端测试：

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
ros2 topic echo /lcosr/task/status
ros2 topic echo /lcosr/blackbox/event
cat ~/.lcosr/reports/mission_report.json
```

## V4F-Vis 演示流程

1. 启动增强 Gazebo world：

```bash
ros2 launch lcosr_bringup sim_two_robots.launch.py \
  world_name:=enhanced_lunar_yard \
  gui:=true
```

2. 启动 V4F mission：

```bash
ros2 launch lcosr_bringup lcosr_v4f_conductivity_quality_mission.launch.py
```

3. 启动 RViz2 可视化：

```bash
ros2 launch lcosr_bringup lcosr_v4f_visualization.launch.py
```

4. 启动 perception 与 affordance：

```bash
ros2 run lcosr_sim aruco_test_image_publisher
ros2 launch lcosr_perception perception.launch.py \
  image_topic:=/lcosr/test/aruco_image \
  debug_image_topic:=/lcosr/perception/debug_image \
  source_robot:=robot_a \
  source_sensor:=test_image
ros2 launch lcosr_affordance affordance.launch.py
```

5. 观察：

```bash
ros2 topic echo /lcosr/visualization/mission_markers
cat ~/.lcosr/reports/mission_report.json
```

6. 关键判定：

- `simple_lunar_yard` 与 `enhanced_lunar_yard` 都能启动
- `gui:=true` 时 Gazebo GUI 可打开
- `gui:=false` 时 headless smoke 可运行
- RViz2 能显示 mission markers
- V4F 主链路仍能到 `scenario_complete`

## Gazebo 视角无法操作排查

```bash
ps aux | grep gz
gzclient
echo $DISPLAY
rviz2
xeyes
```

- 如果 `gzserver` 在但没有窗口，先单独执行 `gzclient`
- 如果 `echo $DISPLAY` 为空，先检查图形会话或 X11 转发
- 如果 `rviz2` 和 `xeyes` 也打不开，问题通常在桌面环境而不在 LCOS-R
- 如果只想先做功能验证，使用 `gui:=false`

## 双车控制

控制 `robot_a`：

```bash
ros2 topic pub /robot_a/cmd_vel geometry_msgs/msg/Twist \
"{linear: {x: 0.25}, angular: {z: 0.0}}" -r 10
```

控制 `robot_b`：

```bash
ros2 topic pub /robot_b/cmd_vel geometry_msgs/msg/Twist \
"{linear: {x: 0.0}, angular: {z: 0.45}}" -r 10
```

安装 `teleop_twist_keyboard`：

```bash
sudo apt install ros-humble-teleop-twist-keyboard
```

用 `teleop_twist_keyboard` 控制 `robot_a`：

```bash
ros2 run teleop_twist_keyboard teleop_twist_keyboard --ros-args -r cmd_vel:=/robot_a/cmd_vel
```

用 `teleop_twist_keyboard` 控制 `robot_b`：

```bash
ros2 run teleop_twist_keyboard teleop_twist_keyboard --ros-args -r cmd_vel:=/robot_b/cmd_vel
```

## 查看 odom、scan、tf

```bash
ros2 topic list | grep robot_a
ros2 topic list | grep robot_b

ros2 topic echo /robot_a/odom --once
ros2 topic echo /robot_b/odom --once

ros2 topic echo /robot_a/scan --once
ros2 topic echo /robot_b/scan --once

ros2 topic hz /robot_a/camera/image_raw
ros2 topic echo /robot_a/camera/camera_info --once

ros2 topic echo /tf --once
ros2 topic echo /tf_static --once
```

## V3.5 查看角色与黑匣子

```bash
ros2 topic echo /lcosr/role_assignment
ros2 topic echo /lcosr/blackbox/event
cat ~/.lcosr/reports/mission_report.json
```

## V4A 查看运动状态

```bash
ros2 topic echo /lcosr/motion/status
ros2 topic echo /lcosr/blackbox/event
ros2 topic echo /robot_b/cmd_vel
ros2 topic echo /robot_b/odom --once
```

手动发布 waypoint goal：

```bash
ros2 topic pub -1 /lcosr/robot_a/goal_pose geometry_msgs/msg/PoseStamped \
"{header: {frame_id: manual_goal}, pose: {position: {x: 0.8, y: 0.0, z: 0.0}, orientation: {w: 1.0}}}"
```

## V3 测试命令

```bash
colcon build --symlink-install
ros2 launch lcosr_bringup display_two_robots.launch.py
ros2 launch lcosr_bringup sim_two_robots.launch.py
ros2 topic list | grep robot_a
ros2 topic echo /robot_a/odom --once
ros2 topic hz /robot_a/camera/image_raw
rqt_image_view /robot_a/camera/image_raw
ros2 launch lcosr_perception perception.launch.py image_topic:=/robot_a/camera/image_raw debug_image_topic:=/lcosr/perception/debug_image source_robot:=robot_a source_sensor:=sim_camera
rqt_image_view /lcosr/perception/debug_image
ros2 topic echo /lcosr/perception/object_evidence
ros2 topic pub /robot_a/cmd_vel geometry_msgs/msg/Twist "{linear: {x: 0.2}, angular: {z: 0.0}}" -r 10
ros2 topic pub /robot_b/cmd_vel geometry_msgs/msg/Twist "{linear: {x: 0.0}, angular: {z: 0.4}}" -r 10
```

## Gazebo 执行层诊断命令

```bash
ros2 topic info -v /robot_a/cmd_vel
ros2 topic info -v /robot_a/odom
ros2 topic info -v /robot_b/cmd_vel
ros2 topic info -v /robot_b/odom

ros2 topic list | grep cmd_vel
ros2 topic list | grep odom

ros2 launch lcosr_bringup sim_two_robots.launch.py 2>&1 | tee /tmp/lcosr_gazebo.log
grep -Ei "diff|drive|joint|wheel|cmd_vel|odom|error|warn|gazebo_ros" /tmp/lcosr_gazebo.log
```

## V3.1B 测试命令

```bash
python3 src/lcosr_sim/scripts/generate_aruco_markers.py
colcon build --symlink-install
source install/setup.bash

ros2 launch lcosr_bringup sim_two_robots.launch.py
ros2 topic list | grep camera
ros2 topic hz /robot_a/camera/image_raw
rqt_image_view /robot_a/camera/image_raw

ros2 launch lcosr_perception perception.launch.py image_topic:=/robot_a/camera/image_raw debug_image_topic:=/lcosr/perception/debug_image source_robot:=robot_a source_sensor:=sim_camera
rqt_image_view /lcosr/perception/debug_image
ros2 topic echo /lcosr/perception/object_evidence

ros2 launch lcosr_affordance affordance.launch.py
ros2 topic echo /lcosr/affordance/object_evidence

sqlite3 ~/.lcosr/memory.db "select id, object_type, source_sensor, affordances, risk_level, status from objects;"
```

如果 Gazebo 渲染导致识别失败，执行保底测试：

```bash
ros2 run lcosr_sim aruco_test_image_publisher
ros2 launch lcosr_perception perception.launch.py image_topic:=/lcosr/test/aruco_image debug_image_topic:=/lcosr/perception/debug_image source_robot:=robot_a source_sensor:=test_image
ros2 topic echo /lcosr/perception/object_evidence
```

## V3.5 测试命令

一键启动：

```bash
ros2 launch lcosr_bringup lcosr_v3_5_roles.launch.py
```

观察角色分配：

```bash
ros2 topic echo /lcosr/role_assignment
ros2 topic echo /lcosr/blackbox/event
```

确定性验证 `InsertCable`：

```bash
ros2 launch lcosr_multi_robot role_manager.launch.py
ros2 topic pub --once /lcosr/task/status std_msgs/msg/String \
'{"data":"{\"state\":\"InsertCable\"}"}'
```

确定性验证 `RecoverIfFailed`：

```bash
ros2 launch lcosr_multi_robot role_manager.launch.py
ros2 topic pub --once /lcosr/task/status std_msgs/msg/String \
'{"data":"{\"state\":\"RecoverIfFailed\"}"}'
```

查看 JSON 报告中的角色记录：

```bash
cat ~/.lcosr/reports/mission_report.json
```

## V4A 测试命令

启动 Gazebo 双车：

```bash
ros2 launch lcosr_bringup sim_two_robots.launch.py
```

启动 simple motion controller：

```bash
ros2 launch lcosr_motion simple_motion.launch.py
```

发布测试 goal：

```bash
ros2 run lcosr_motion goal_sequence_publisher --robot robot_a --goal operator_pose
ros2 run lcosr_motion goal_sequence_publisher --robot robot_b --goal anchor_pose
```

查看状态与控制输出：

```bash
ros2 topic echo /lcosr/motion/status
ros2 topic echo /robot_b/cmd_vel
ros2 topic echo /robot_b/odom --once
ros2 topic echo /lcosr/blackbox/event
```

## V4A End-to-End Acceptance

推荐按以下顺序执行：

```bash
colcon build --symlink-install
source install/setup.bash

ros2 launch lcosr_bringup sim_two_robots.launch.py
ros2 launch lcosr_motion simple_motion.launch.py

ros2 run lcosr_motion goal_sequence_publisher --robot robot_b --goal anchor_pose
ros2 run lcosr_motion goal_sequence_publisher --robot robot_a --goal operator_pose
```

验收观察项：

```bash
ros2 topic echo /lcosr/motion/status
ros2 topic echo /lcosr/blackbox/event
ros2 topic echo /robot_a/odom
ros2 topic echo /robot_b/odom
ros2 topic echo /robot_a/cmd_vel
ros2 topic echo /robot_b/cmd_vel
```

通过标准：

- `robot_b` 收到 `anchor_pose` 后移动并发布 `REACHED`
- `robot_a` 收到 `operator_pose` 后移动并发布 `REACHED`
- 到点后 `/robot_a/cmd_vel`、`/robot_b/cmd_vel` 回零
- `/lcosr/blackbox/event` 出现 `motion_reached`
- 无仿真或 odom 丢失时，仍会按超时发布 `FAILED`

已验证结果：

- `robot_b -> anchor_pose -> REACHED`
- `robot_a -> operator_pose -> REACHED`
- `motion_reached` 黑匣子事件正常
- `No odom received` 场景下 `FAILED` 正常

## V4B Role-Motion Test

启动 Gazebo：

```bash
ros2 launch lcosr_bringup sim_two_robots.launch.py
```

启动 V4B：

```bash
ros2 launch lcosr_bringup lcosr_v4b_role_motion.launch.py
```

注入 `InsertCable`：

```bash
ros2 topic pub --once /lcosr/task/status std_msgs/msg/String \
'{"data":"{\"state\":\"InsertCable\"}"}'
```

观察：

```bash
ros2 topic echo /lcosr/role_assignment
ros2 topic echo /lcosr/robot_a/goal_pose
ros2 topic echo /lcosr/robot_b/goal_pose
ros2 topic echo /lcosr/motion/status
ros2 topic echo /lcosr/blackbox/event
```

注入 `RecoverIfFailed`：

```bash
ros2 topic pub --once /lcosr/task/status std_msgs/msg/String \
'{"data":"{\"state\":\"RecoverIfFailed\"}"}'
```

查看报告：

```bash
cat ~/.lcosr/reports/mission_report.json
```

通过标准：

- `InsertCable` 发布 `robot_a=Operator, robot_b=Anchor`
- `InsertCable` 自动发布 `robot_a=operator_pose, robot_b=anchor_pose`
- 两车分别移动并发布 `REACHED`
- `RecoverIfFailed` 自动发布 `robot_b=inspect_pose`
- `/lcosr/blackbox/event` 记录 `goal_dispatched` 和 `motion_reached`
- `mission_report.json` 保留 `role_assignments` 和 motion/goal events

## 验收标准

- `colcon build --symlink-install` 通过
- `ros2 launch lcosr_bringup display_two_robots.launch.py` 能在 RViz2 中同时看到 `robot_a` 和 `robot_b`
- `ros2 launch lcosr_bringup sim_two_robots.launch.py` 能在 Gazebo Classic 中生成两台车
- `/robot_a/camera/image_raw` 正常发布
- `rqt_image_view /robot_a/camera/image_raw` 能看到 Gazebo 相机画面
- perception 能订阅 `/robot_a/camera/image_raw`
- `/lcosr/perception/debug_image` 正常发布
- `aruco_4.png` 生成成功
- Gazebo world 加载 `aruco_board`
- 若 Gazebo 识别成功，`/lcosr/perception/object_evidence` 中出现 `connector_base`
- 若 Gazebo 识别受渲染影响，`aruco_test_image_publisher` 能验证 perception 链路
- `ros2 launch lcosr_bringup lcosr_v3_5_roles.launch.py` 可启动
- `/lcosr/role_assignment` 能看到 `robot_a` / `robot_b` 角色
- `InsertCable` 阶段 `robot_a=Operator, robot_b=Anchor`
- `RecoverIfFailed` 阶段 `robot_a=Operator, robot_b=Inspector`
- `/lcosr/blackbox/event` 记录 `role_assigned`
- `mission_report.json` 包含 `role_assignments`
- `ros2 launch lcosr_bringup lcosr_v4b_role_motion.launch.py` 可启动
- 注入 `InsertCable` 后自动发布两车 goal
- 注入 `RecoverIfFailed` 后 `robot_b` 自动切换 `inspect_pose`
- `/lcosr/blackbox/event` 记录 `goal_dispatched`
- `robot_a` 收到 goal 后能移动
- `robot_b` 收到 goal 后能移动
- 到达目标后 `cmd_vel` 归零
- `/lcosr/motion/status` 发布 `REACHED`
- `/lcosr/blackbox/event` 记录 `motion_reached`
- `odom` 超时或 `motion_timeout` 超时时发布 `FAILED`
- `/robot_a/cmd_vel` 和 `/robot_b/cmd_vel` 可分别驱动两台车
- `/robot_a/odom`、`/robot_b/odom` 正常发布
- `/robot_a/scan`、`/robot_b/scan` 正常发布
- TF 中可以看到 `robot_a_*` 和 `robot_b_*` 两套 frame
- 不影响 V1、V2、V2.5、V3 已有 launch 和消息接口

## 常见报错与排查

`xacro: command not found`

```bash
source /opt/ros/humble/setup.bash
sudo apt install ros-humble-xacro
```

`package 'gazebo_ros' not found`

```bash
source /opt/ros/humble/setup.bash
sudo apt install ros-humble-gazebo-ros-pkgs
```

`aruco_4.png` 没有生成：

- 先确认 `python3 -c "import cv2; print(hasattr(cv2, 'aruco'))"` 返回 `True`
- 再运行 `python3 src/lcosr_sim/scripts/generate_aruco_markers.py`
- 检查 `src/lcosr_sim/models/aruco_board/materials/textures/`

`/robot_a/camera/image_raw` 没有数据：

- 确认 `libgazebo_ros_camera.so` 已随 `gazebo_ros` 安装
- 检查 `ros2 topic list | grep camera`
- 确认 `spawn_entity.py` 成功，且机器人没有 spawn 失败
- 重启 Gazebo 后再次执行 `ros2 topic hz /robot_a/camera/image_raw`

Gazebo 相机有画面，但 ArUco 识别不到：

- 先看 `rqt_image_view /robot_a/camera/image_raw`，确认板子确实在视野中
- 使用 `teleop_twist_keyboard` 微调 `robot_a` 朝向和距离
- 查看 `/lcosr/perception/debug_image` 是否至少出现 `No tag detected`
- 用 `ros2 run lcosr_sim aruco_test_image_publisher` 验证感知链路本身
- 如果 test publisher 能识别，而 Gazebo 图像不能识别，问题通常在贴图分辨率、视角、渲染 aliasing 或距离

`/lcosr/role_assignment` 没有消息：

- 确认 `role_manager_node` 正在运行
- 确认 `/lcosr/task/status` 有消息
- 若做确定性测试，检查发布内容里包含 `{"state":"InsertCable"}` 这类 JSON

`mission_report.json` 里没有 `role_assignments`：

- 确认 `blackbox_node` 正在运行
- 确认 `role_manager_node` 已实际发布过 `/lcosr/role_assignment`
- 等待 `blackbox_node` 的 10 秒定时保存，或结束节点后查看最终输出

`/lcosr/motion/status` 没有消息：

- 确认 `simple_waypoint_controller` 正在运行
- 确认对应机器人 `/robot_a/odom` 或 `/robot_b/odom` 正常发布
- 确认 goal 发到了 `/lcosr/{robot_id}/goal_pose`

机器人不动但 `cmd_vel` 在发：

- 确认 Gazebo 双车仿真已经启动
- 确认控制对象是 `/robot_a/cmd_vel` 或 `/robot_b/cmd_vel`
- 用 `ros2 topic echo /robot_b/odom --once` 看 odom 是否变化
- 也可以直接绕过控制器验证底盘层：

```bash
ros2 topic pub /robot_a/cmd_vel geometry_msgs/msg/Twist \
"{linear: {x: 0.2}, angular: {z: 0.0}}" -r 10
ros2 topic echo /robot_a/odom --once
```

  如果 odom 仍然基本不变化，优先检查 `lcosr_diff_drive.urdf.xacro` 中 Gazebo diff-drive 插件、轮地接触参数与话题映射，而不是 `lcosr_motion`

机器人一直转圈不前进：

- 当前控制器会先对准朝向再前进
- 如果起点和目标太近，可能很快直接进入 `REACHED`
- 可以换一个更远的 preset goal 再测，例如 `anchor_pose` 或 `operator_pose`

Gazebo 启动了但没有机器人：

```bash
ros2 topic echo /robot_a/robot_description --once
ros2 topic echo /robot_b/robot_description --once
```

如果没有描述消息，先确认：

```bash
source ~/lcosr_ws/install/setup.bash
```

`/robot_a/scan` 没有数据：

- 确认 Gazebo 已正常加载 `libgazebo_ros_ray_sensor.so`
- 确认机器人没有掉出地面或 spawn 失败
- 检查 `ros2 topic list | grep scan`

`rqt_image_view` 打不开图像：

- 确认本机已安装 `ros-humble-rqt-image-view`
- 确认图像话题确实在发布：`ros2 topic hz /robot_a/camera/image_raw`
- 如果是远程无桌面环境，优先先用 `ros2 topic hz` 验证，再在本地图形环境打开

`/robot_a/odom` 有数据但车不动：

- 确认持续发布 `cmd_vel`，而不是只发一次
- 确认话题名是 `/robot_a/cmd_vel` 或 `/robot_b/cmd_vel`
- 确认没有把 `robot_a` 的命令发到 `robot_b`

RViz 中只有一台车或 frame 冲突：

- 确认 xacro 生成时使用不同 `prefix`
- 确认 frame 名称是 `robot_a_base_link` 与 `robot_b_base_link`
- 确认 RViz Fixed Frame 为 `world`

## V5A-D-BaseScene 月面基地场景

本批更新新增 `lunar_base` 作为 LCOS-R 月面基地展示 world。`lunar_base` 是“月面基地场景”，用于双车、施工区、SLAM 建图和后续 Nav2 展示准备；`lunar_exploration` 保留为“探索建图场景”；`enhanced_lunar_yard` 保留为旧 V4F-Vis 演示场景。

生成高度图：

```bash
cd ~/lcosr_ws
python3 src/lcosr_sim/scripts/generate_lunar_heightmap.py
```

Build：

```bash
source /opt/ros/humble/setup.bash
colcon build --symlink-install
source install/setup.bash
```

启动月面基地 GUI：

```bash
ros2 launch lcosr_bringup sim_two_robots.launch.py \
  world_name:=lunar_base \
  gui:=true
```

Headless smoke：

```bash
ros2 launch lcosr_bringup sim_two_robots.launch.py \
  world_name:=lunar_base \
  gui:=false
```

检查双车传感器：

```bash
ros2 topic list | grep robot_a
ros2 topic echo /robot_a/odom --once
ros2 topic echo /robot_a/scan --once
```

如果 Gazebo 找不到 heightmap，先确认 `src/lcosr_sim/materials/textures/lunar_heightmap.png` 已生成，然后重新 `colcon build --symlink-install` 并 `source install/setup.bash`。`gazebo_two_robots.launch.py` 会为 `lunar_base` / `lunar_exploration` 生成 `/tmp/lcosr_<world>.generated.world`；对包含 heightmap/material 相对路径的 world，会替换为绝对路径，避免 Gazebo Classic 相对路径解析失败。

本批只修改 `lcosr_sim`、`lcosr_bringup` 的双车仿真入口、文档和 `demo_gui.sh` 的 world 参数默认值；没有修改 V4F 主任务链路，没有修改消息接口，也不启动 Nav2、AMCL、V4F mission 或 `simple_waypoint_controller` 作为 smoke 验收的一部分。
