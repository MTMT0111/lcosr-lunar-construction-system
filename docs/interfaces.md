# LCOS-R 消息接口文档

## 消息定义

### ObjectEvidence.msg
```idl
# 证据加权对象观测 (EW-CMF)
string object_id         # 唯一标识, 如 "truss_01"
string object_type       # 对象类型, 如 "truss", "cable", "connector"
string source_robot      # 报告机器人
float32 confidence       # 检测置信度 [0.0, 1.0]
geometry_msgs/Pose pose  # 全局坐标系下的位姿
string description       # 人类可读描述
string status            # observed | verified | cross_verified | stale
builtin_interfaces/Time stamp
```

### RobotRole.msg
```idl
# 机器人角色分配与状态
string robot_id          # 机器人标识
string role              # scout | carrier | operator | anchor | inspector | relay | idle
float32 battery_level    # 剩余电量 [0.0, 1.0]
string task_state        # idle | busy | recovering | fault | complete
builtin_interfaces/Time stamp
```

### QualityGateStatus.msg
```idl
# 质量门控验证结果
string gate_name              # MapCertified | PathSafe | GraspStable | InsertionVerified | ReturnSafe
string status                 # inactive | pending | passed | failed
string task_id                # 关联任务
float32 required_threshold    # 通过阈值
float32 measured_value        # 实际测量值
string failure_reason         # 失败原因
builtin_interfaces/Time stamp
```

### BlackboxEvent.msg
```idl
# 黑匣子事件记录
string event_type             # task_state_change | quality_gate_event | recovery_action | mission_event | system_event
string source                 # 来源节点
string severity               # info | warn | error | critical
string description            # 事件描述
float32 mission_time_sec      # 任务已运行时间
builtin_interfaces/Time stamp
```

## 话题列表

| 话题 | 类型 | 发布者 | 说明 |
|------|------|--------|------|
| `/lcosr/perception/object_evidence` | ObjectEvidence | (外部) | 感知层输入 |
| `/lcosr/task/status` | std_msgs/String | task_manager | 状态机当前状态 (JSON) |
| `/lcosr/task/role_assignment` | RobotRole | task_manager | 角色分配 |
| `/lcosr/quality_gate/status` | QualityGateStatus | quality_gate | 门控状态 |
| `/lcosr/blackbox/event` | BlackboxEvent | memory/task/qgate/外部 | 事件记录 |
| `/lcosr/memory/summary` | std_msgs/String | memory | 记忆摘要 |
