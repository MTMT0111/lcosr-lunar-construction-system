# Flight-recorder style event for mission traceability
# Every significant system event is logged via this message

string event_type             # "task_state_change" | "quality_gate_event" | "recovery_action" | "mission_event" | "system_event"
string source                 # Originating node, e.g. "task_manager", "quality_gate", "memory"
string severity               # "info" | "warn" | "error" | "critical"
string description            # Human-readable event description
float32 mission_time_sec      # Elapsed mission time in seconds
builtin_interfaces/Time stamp
