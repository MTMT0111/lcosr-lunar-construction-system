# 运行操作手册

## 快速启动

```bash
# 终端 1: 启动核心系统
cd ~/lcosr_ws
source install/setup.bash
ros2 launch lcosr_bringup lcosr_core.launch.py
```

## 测试命令

### 模拟对象检测
```bash
# 新终端
source ~/lcosr_ws/install/setup.bash

# 发布一个桁架对象
ros2 topic pub /lcosr/perception/object_evidence lcosr_interfaces/msg/ObjectEvidence \
  "{object_id: 'truss_01', object_type: 'truss', source_robot: 'robot_a', \
    confidence: 0.87, pose: {position: {x: 1.2, y: 3.4, z: 0.0}, \
    orientation: {x: 0.0, y: 0.0, z: 0.0, w: 1.0}}, \
    description: 'Main structural truss segment A', status: 'observed'}" --rate 1
```

### 模拟多个对象
```bash
# 发布多个证据
ros2 topic pub /lcosr/perception/object_evidence lcosr_interfaces/msg/ObjectEvidence \
  "{object_id: 'cable_01', object_type: 'cable', source_robot: 'robot_b', \
    confidence: 0.92, pose: {position: {x: 5.0, y: 2.0, z: 0.5}, \
    orientation: {x: 0.0, y: 0.0, z: 0.0, w: 1.0}}, \
    description: 'Power cable drum', status: 'observed'}" --rate 0.5

ros2 topic pub /lcosr/perception/object_evidence lcosr_interfaces/msg/ObjectEvidence \
  "{object_id: 'connector_base', object_type: 'connector', source_robot: 'robot_a', \
    confidence: 0.75, pose: {position: {x: 8.0, y: 1.5, z: 0.2}, \
    orientation: {x: 0.0, y: 0.0, z: 0.0, w: 1.0}}, \
    description: 'Docking connector base plate', status: 'observed'}" --rate 0.5
```

### 观察话题
```bash
# 查看任务状态
ros2 topic echo /lcosr/task/status

# 查看质量门控
ros2 topic echo /lcosr/quality_gate/status

# 查看黑匣子事件
ros2 topic echo /lcosr/blackbox/event
```

## 检查数据库

```bash
# 查看 SQLite 数据库
sqlite3 ~/.lcosr/memory.db "SELECT * FROM objects;"
sqlite3 ~/.lcosr/memory.db "SELECT * FROM mission_events;"

# 检查 SQLite 稳定性参数
sqlite3 ~/.lcosr/memory.db "PRAGMA journal_mode;"
sqlite3 ~/.lcosr/memory.db "PRAGMA busy_timeout;"
```

说明：`memory_node` 默认使用 WAL 模式，可能生成 `memory.db-wal` 和 `memory.db-shm`，这是 SQLite 正常行为。

## 查看报告输出

```bash
cat ~/.lcosr/reports/mission_report.json
cat ~/.lcosr/reports/mission_events.csv
find ~/.lcosr/reports -maxdepth 2 -type f
```

`blackbox_node` 默认同时保留 legacy 报告文件，并在 `~/.lcosr/reports/<run_id>/` 下写入本次运行报告。`mission_report.json` 中的 `run_metadata` 可用于比赛演示复盘。

## 系统稳定性更新报告

```bash
cat ~/lcosr_ws/docs/system_stability_report.md
```

## ros2 CLI 调试

```bash
# 列出所有节点
ros2 node list

# 列出所有话题
ros2 topic list

# 查看话题类型
ros2 topic info /lcosr/task/status

# 查看节点信息
ros2 node info /memory_node
ros2 node info /task_manager_node
```
