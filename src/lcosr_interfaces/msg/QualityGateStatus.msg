# Quality gate verification result
# Each gate defines a pass/fail threshold for a construction task

string gate_name              # "MapCertified" | "PathSafe" | "GraspStable" | "InsertionVerified" | "ReturnSafe"
string status                 # "inactive" | "pending" | "passed" | "failed"
string task_id                # Associated task identifier
float32 required_threshold    # Minimum value to pass
float32 measured_value        # Actual measured metric
string failure_reason         # Description if failed
builtin_interfaces/Time stamp
