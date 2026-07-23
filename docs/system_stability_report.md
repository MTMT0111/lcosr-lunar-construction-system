# LCOS-R 系统稳定性更新报告

本报告记录第一批系统级稳定性增强。目标是提高 V4F 证据/质量门控主链路、EW-CMF SQLite 读写、Blackbox 报告和 V5A 仿真时间一致性的工程可靠性，同时不破坏现有演示入口。

## 更新范围

本批改动遵守以下边界：

- 不修改 `ObjectEvidence.msg`。
- 不修改 `QualityGateStatus.msg`。
- 不重构 package 划分。
- 不删除、不替换 V4F 主任务链路。
- 不新增 V5B Nav2 导航包；V5B 作为下一阶段单独实施。

## 已完成改动

### 1. EW-CMF SQLite 稳定性

涉及文件：

- `src/lcosr_memory/lcosr_memory/memory_node.py`
- `src/lcosr_mission/lcosr_mission/scenario_runner_node.py`
- `src/lcosr_quality_gate/lcosr_quality_gate/insertion_quality_evaluator_node.py`

改动内容：

- `memory_node` 新增参数：
  - `db_path`，默认 `~/.lcosr/memory.db`
  - `sqlite_busy_timeout_ms`，默认 `5000`
  - `sqlite_journal_mode`，默认 `WAL`
- SQLite writer 启用：
  - `PRAGMA journal_mode=WAL`
  - `PRAGMA synchronous=NORMAL`
  - `PRAGMA busy_timeout=<sqlite_busy_timeout_ms>`
- `scenario_runner_node` 和 `insertion_quality_evaluator_node` 改为只读 URI reader：
  - `mode=ro`
  - `cache=shared`
  - `PRAGMA query_only=ON`
  - `PRAGMA busy_timeout=<sqlite_busy_timeout_ms>`

意义：

- 减少多节点读写 `memory.db` 时的锁竞争。
- 避免 reader 意外创建或修改 DB。
- 保持现有 schema 和业务逻辑不变。

注意：WAL 模式下会出现 `memory.db-wal` 和 `memory.db-shm`，这是 SQLite 正常行为。

### 2. Quality Gate failed 可观测性

涉及文件：

- `src/lcosr_mission/lcosr_mission/scenario_runner_node.py`

改动内容：

- `scenario_runner_node` 现在区分：
  - gate 未收到：`quality_gate_waiting`
  - gate 通过：`quality_gate_passed`
  - gate 明确失败：`quality_gate_failed`
- `quality_gate_failed` 使用 `warn` 级别。
- failed event description 包含：
  - gate name
  - failure reason
  - measured score
  - required threshold
- 增加去重集合，避免 failed 状态在 0.2s tick 中重复刷屏。
- timeout 文案可区分 “等待超时” 和 “失败后超时”。

本批未改变推进语义：quality gate failed 后，当前 stage 仍由已有 timeout 机制处理，不立即自动推进或进入 recovery。这样可以增强可观测性，同时降低对 V4F 主链路的破坏风险。

### 3. Blackbox 报告可追溯性

涉及文件：

- `src/lcosr_blackbox/lcosr_blackbox/blackbox_node.py`

改动内容：

- 新增参数：
  - `report_dir`，默认 `~/.lcosr/reports`
  - `run_id`，默认启动时间戳 `YYYYMMDD_HHMMSS`
  - `write_run_subdir`，默认 `true`
  - `write_legacy_files`，默认 `true`
- 默认仍写兼容路径：
  - `~/.lcosr/reports/mission_report.json`
  - `~/.lcosr/reports/mission_events.csv`
- 同时写 run 子目录：
  - `~/.lcosr/reports/<run_id>/mission_report.json`
  - `~/.lcosr/reports/<run_id>/mission_events.csv`
- `mission_report.json` 新增 `run_metadata`：
  - `run_id`
  - `report_dir`
  - `run_report_dir`
  - `started_at`
  - `generated_at`
  - `mission_active`
  - `node_name`
- CSV 字段保持不变，兼容已有脚本。
- 报告写入失败时记录 error，不直接让节点崩溃。

意义：

- 支持多次演示报告归档。
- 便于比赛答辩展示不同 run 的黑匣子复盘。
- 保持旧路径兼容。

### 4. V5A 仿真时间一致性

涉及文件：

- `src/lcosr_sim/launch/gazebo_two_robots.launch.py`
- `src/lcosr_bringup/launch/sim_two_robots.launch.py`
- `src/lcosr_slam/launch/robot_a_slam.launch.py`
- `src/lcosr_bringup/launch/lcosr_v5a_robot_a_slam_demo.launch.py`

改动内容：

- `gazebo_two_robots.launch.py` 新增 `use_sim_time` 参数，默认 `true`。
- `sim_two_robots.launch.py` 透传 `use_sim_time`。
- `robot_a_slam.launch.py` 新增 `use_sim_time` 参数，并覆盖 SLAM Toolbox 参数。
- `lcosr_v5a_robot_a_slam_demo.launch.py` 顶层透传 `use_sim_time` 给 sim、SLAM 和 RViz。

意义：

- 降低 SLAM/RViz/TF 时间戳不一致风险。
- 为 V5B Nav2 接入做准备。

## 验收命令

### 构建

```bash
cd ~/lcosr_ws
colcon build --packages-select \
  lcosr_memory \
  lcosr_mission \
  lcosr_quality_gate \
  lcosr_blackbox \
  lcosr_sim \
  lcosr_slam \
  lcosr_bringup
source install/setup.bash
```

### SQLite WAL 检查

```bash
ros2 run lcosr_memory memory_node
```

另一个终端：

```bash
sqlite3 ~/.lcosr/memory.db "PRAGMA journal_mode;"
sqlite3 ~/.lcosr/memory.db "PRAGMA busy_timeout;"
```

期望：

- `journal_mode` 为 `wal`。
- `busy_timeout` 为 `5000` 或配置值。

### V4F 正常路径

```bash
ros2 launch lcosr_bringup lcosr_v4f_conductivity_quality_mission.launch.py fail_mode:=false
```

观察：

```bash
ros2 topic echo /lcosr/quality_gate/status
ros2 topic echo /lcosr/blackbox/event
```

期望：

- `InsertionVerified` 最终 `passed`。
- Blackbox 出现 `quality_gate_passed`。
- V4F 主流程保持可用。

### V4F 失败路径

```bash
ros2 launch lcosr_bringup lcosr_v4f_conductivity_quality_mission.launch.py fail_mode:=true
```

期望：

- `/lcosr/quality_gate/status` 中 `status=failed`。
- `/lcosr/blackbox/event` 中出现 `quality_gate_failed`。
- severity 为 `warn`。
- description 包含失败原因和 score/threshold。

### Blackbox 报告

```bash
ls -R ~/.lcosr/reports
cat ~/.lcosr/reports/mission_report.json
cat ~/.lcosr/reports/mission_events.csv
```

期望：

- legacy 文件仍存在。
- JSON 中包含 `run_metadata`。
- run 子目录中有同名报告文件。
- CSV 字段保持原有格式。

### V5A use_sim_time

```bash
ros2 launch lcosr_bringup lcosr_v5a_robot_a_slam_demo.launch.py \
  use_sim_time:=true gui:=false rviz:=false
```

检查：

```bash
ros2 param get /robot_a/robot_state_publisher use_sim_time
ros2 param get /robot_b/robot_state_publisher use_sim_time
ros2 param get /async_slam_toolbox_node use_sim_time
```

期望均为 `true`。

## 下一步修改计划：V5B Nav2 单车导航

V5B 已作为独立导航能力实施入口，不与 Stability-1 稳定性修复混在一起。

目标：让 `robot_a` 在 `enhanced_lunar_yard` 中基于已保存地图完成 Nav2 `NavigateToPose` 单车导航闭环。

开发顺序：

1. 用 V5A-C 保存地图：
   - `src/lcosr_slam/maps/enhanced_lunar_yard.yaml`
   - `src/lcosr_slam/maps/enhanced_lunar_yard.pgm`
2. 新增 `src/lcosr_navigation` package。
3. 新增 `config/robot_a_nav2_params.yaml`，显式配置：
   - `map`
   - `robot_a_odom`
   - `robot_a_base_link`
   - `/robot_a/scan`
   - `/robot_a/odom`
   - `/robot_a/cmd_vel`
4. 新增 `launch/robot_a_nav2.launch.py`。
5. 新增 bringup 入口：
   - `lcosr_v5b_robot_a_nav2_demo.launch.py`
6. 验证 RViz 中 map、scan、AMCL pose、Nav2 goal 和 robot_a 运动。
7. 后续 V5D 再做 Nav2 action bridge：
   - `/lcosr/robot_a/goal_pose -> NavigateToPose -> /lcosr/motion/status`

关键风险：

- 地图文件当前需要先由 V5A-C 生成，V5B launch 通过 `map:=...` 显式传入地图路径。
- 不要同时启动 SLAM mapping 和 AMCL，避免 `map -> robot_a_odom` TF 冲突。
- 不要同时启动 `simple_waypoint_controller`、`mapping_patrol_node`、teleop 持续发布器和 Nav2 controller，避免 `/robot_a/cmd_vel` 冲突。
- V5B 全链路继续使用 `use_sim_time:=true`，并传给 Gazebo、Nav2 和 RViz。
- 若需要保留演示复盘，可另行启动或接入 `blackbox_node`，沿用 `run_id` 归档约定。
- Nav2 目标 frame 应使用 `map`，不要继续使用 `world`。
