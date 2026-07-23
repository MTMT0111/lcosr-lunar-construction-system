# LCOS-R 系统架构文档

## 总体架构

LCOS-R 采用十层架构设计，V1 实现核心四层闭环：

```
┌──────────────────────────────────────────────────────────┐
│                   LCOS-R Core System                     │
│                                                          │
│  ┌─────────────┐  ┌─────────────┐  ┌───────────────┐   │
│  │  Memory Node │  │ Task Mgr    │  │ Quality Gate  │   │
│  │  (EW-CMF)    │◄─┤ (State Mach)├──┤ (Verifier)    │   │
│  └──────┬───────┘  └──────┬──────┘  └───────┬───────┘   │
│         │                  │                  │           │
│         └──────────────────┼──────────────────┘           │
│                            ▼                              │
│  ┌─────────────────────────────────────────────────┐     │
│  │               Black Box Recorder                 │     │
│  │         (mission_report.json + events.csv)       │     │
│  └─────────────────────────────────────────────────┘     │
│                                                          │
│  Topic Flow:                                              │
│  /lcosr/perception/object_evidence  →  Memory Node       │
│  /lcosr/task/status                  →  Blackbox          │
│  /lcosr/quality_gate/status          →  Blackbox          │
│  /lcosr/blackbox/event               →  Blackbox          │
│  /lcosr/task/role_assignment         →  (future)          │
└──────────────────────────────────────────────────────────┘
```

## 节点职责

### memory_node (lcosr_memory)
- 订阅 `/lcosr/perception/object_evidence`
- 将观测结果写入 SQLite (`~/.lcosr/memory.db`)
- 发布黑匣子事件
- 定期输出记忆摘要

### task_manager_node (lcosr_task_manager)
- 状态机：DetectObjects → BuildMemory → AssignRoles → InsertCable → ConductivityCheck → RecoverIfFailed → MissionReport
- 发布 `/lcosr/task/status`
- 发布角色分配 `/lcosr/task/role_assignment`
- 模拟失败恢复流程

### quality_gate_node (lcosr_quality_gate)
- V1 实现 MapCertified（地图覆盖率 > 80%）和 InsertionVerified（插接公差 < 0.8mm）
- 发布 `/lcosr/quality_gate/status`
- 只有前序门通过才激活后续门

### blackbox_node (lcosr_blackbox)
- 聚合任务状态、质量门控、事件消息
- 输出到 `~/.lcosr/reports/mission_events.csv` 和 `~/.lcosr/reports/mission_report.json`

## 设计原则

1. **Python 优先** — V1 全部使用 Python，快速迭代
2. **可观测性** — 所有状态变更发布为 BlackboxEvent
3. **可替换性** — 每个节点独立可替换
4. **无外部依赖** — V1 不依赖 Nav2/Gazebo/机械臂
