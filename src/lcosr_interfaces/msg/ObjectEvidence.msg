# Evidence-weighted object observation for EW-CMF.
# V2 carries visual-tag perception evidence plus affordance annotations.

string object_id
string object_type
string source_robot
string source_sensor
float64 confidence
geometry_msgs/PoseStamped pose
bool verified
string[] affordances
string risk_level
builtin_interfaces/Time stamp
