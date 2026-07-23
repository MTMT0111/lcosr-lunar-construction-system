# Robot role assignment and status for fluid role-switching

string robot_id          # Robot identifier, e.g. "robot_a"
string role              # "scout" | "carrier" | "operator" | "anchor" | "inspector" | "relay" | "idle"
float32 battery_level    # Battery remaining [0.0, 1.0]
string task_state        # "idle" | "busy" | "recovering" | "fault" | "complete"
builtin_interfaces/Time stamp
