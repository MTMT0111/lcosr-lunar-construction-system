#!/bin/bash
# ============================================================
# LCOS-R V4F Demo with GUI (Gazebo + RViz)
# Run this to see the full pipeline in action
# ============================================================

set -e
SCRIPT_START=$(date +%s)

# Colors
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
CYAN='\033[0;36m'
NC='\033[0m' # No Color

ok()   { echo -e "${GREEN}[OK]${NC} $1"; }
info() { echo -e "${BLUE}[..]${NC} $1"; }
warn() { echo -e "${YELLOW}[!!]${NC} $1"; }
fail() { echo -e "${RED}[XX]${NC} $1"; }
step() { echo -e "\n${CYAN}===== $1 =====${NC}"; }

source /opt/ros/humble/setup.bash
source ~/lcosr_ws/install/setup.bash
export DISPLAY=:0
WORLD_NAME="${1:-lunar_base}"


PID_LIST=()

cleanup() {
  step "CLEANUP"
  info "Stopping all processes..."
  for pid in "${PID_LIST[@]}"; do
    kill $pid 2>/dev/null || true
  done
  pkill -f gzserver 2>/dev/null || true
  pkill -f gzclient 2>/dev/null || true
  pkill -f rviz2 2>/dev/null || true
  wait 2>/dev/null
  ok "All processes stopped"
}
trap cleanup EXIT

step "1. CLEAN OLD DATA"
rm -f ~/.lcosr/memory.db
rm -rf ~/.lcosr/reports
mkdir -p ~/.lcosr/reports
ok "Memory and reports cleared"

step "2. START GAZEBO"
info "Launching Gazebo with ${WORLD_NAME} (2 robots + ArUco tag_4)..."
info "A Gazebo window should appear on your desktop."
ros2 launch lcosr_bringup sim_two_robots.launch.py world_name:=${WORLD_NAME} gui:=true &
GAZ_PID=$!
PID_LIST+=($GAZ_PID)
sleep 15

if ros2 topic list 2>/dev/null | grep -q robot_a/odom; then
  ok "Gazebo is running with robot_a topics"
else
  fail "Gazebo topics not found"
  info "Trying headless fallback..."
  kill $GAZ_PID 2>/dev/null || true
  ros2 launch lcosr_sim gazebo_two_robots.launch.py world_name:=${WORLD_NAME} gui:=false &
  GAZ_PID=$!
  PID_LIST+=($GAZ_PID)
  sleep 15
fi

step "3. START V4F MISSION"
info "Launching main mission pipeline (memory + blackbox + roles + motion + scenario + quality)..."
ros2 launch lcosr_bringup lcosr_v4f_conductivity_quality_mission.launch.py &
V4F_PID=$!
PID_LIST+=($V4F_PID)
sleep 5
ok "V4F mission started"

step "4. START RVIZ VISUALIZATION"
info "Launching RViz for mission visualization..."
info "An RViz window should appear on your desktop."
ros2 launch lcosr_bringup lcosr_v4f_visualization.launch.py &
VIZ_PID=$!
PID_LIST+=($VIZ_PID)
sleep 4
ok "RViz started"

step "5. START AFFORDANCE"
info "Launching affordance annotation node..."
ros2 launch lcosr_affordance affordance.launch.py &
AFF_PID=$!
PID_LIST+=($AFF_PID)
sleep 2
ok "Affordance started"

step "6. START ARUCO TEST IMAGE PUBLISHER"
info "Launching static ArUco tag_4 image publisher..."
ros2 run lcosr_sim aruco_test_image_publisher &
ARUCO_PID=$!
PID_LIST+=($ARUCO_PID)
sleep 2
ok "ArUco publisher started"

step "7. START PERCEPTION"
info "Launching ArUco detector (connects test image -> object evidence)..."
ros2 launch lcosr_perception perception.launch.py \
  image_topic:=/lcosr/test/aruco_image \
  debug_image_topic:=/lcosr/perception/debug_image \
  source_robot:=robot_a \
  source_sensor:=test_image &
PERC_PID=$!
PID_LIST+=($PERC_PID)
sleep 3
ok "Perception started"

step "8. MONITOR MISSION"
info "All systems launched!"
info "Look at the Gazebo and RViz windows on your desktop."
echo ""
echo -e "${GREEN}====================================================${NC}"
echo -e "${GREEN}  MISSION PROGRESS (refreshing every 3s)${NC}"
echo -e "${GREEN}====================================================${NC}"
echo ""

LAST_STATE=""
while true; do
  STATE_RAW=$(timeout 2 ros2 topic echo /lcosr/task/status --once 2>/dev/null | grep -oP '"state":\s*"[A-Za-z]+"' | head -1 || echo "")
  if [ -n "$STATE_RAW" ]; then
    STATE_VAL=$(echo "$STATE_RAW" | grep -oP '"[A-Za-z]+"$' | tr -d '"')
    if [ "$STATE_VAL" != "$LAST_STATE" ]; then
      MARKER=""
      case "$STATE_VAL" in
        DetectObjects)     MARKER="🛰️  " ;;
        BuildMemory)       MARKER="🧠  " ;;
        AssignRoles)       MARKER="👤 " ;;
        InsertCable)       MARKER="🔧  " ;;
        RecoverIfFailed)   MARKER="🔄  " ;;
        ConductivityCheck) MARKER="⚡  " ;;
        MissionReport)     MARKER="📋  " ;;
        Complete)          MARKER="✅  " ;;
        *)                 MARKER="   " ;;
      esac
      echo -e "${GREEN}${MARKER} $STATE_VAL${NC}"
      LAST_STATE="$STATE_VAL"
      if [ "$STATE_VAL" = "Complete" ]; then
        echo ""
        echo -e "${GREEN}====================================================${NC}"
        echo -e "${GREEN}  🎉 MISSION COMPLETE! 🎉${NC}"
        echo -e "${GREEN}====================================================${NC}"
        break
      fi
    fi
  fi
  sleep 3
done

step "9. RESULTS"
echo ""
echo "--- Quality Gate ---"
timeout 3 ros2 topic echo /lcosr/quality_gate/status --once 2>/dev/null | grep -E "gate_name|status|measured|failure" || echo "(not published)"

echo ""
echo "--- Mission Report Summary ---"
python3 -c "
import json
try:
  with open('$HOME/.lcosr/reports/mission_report.json') as f:
    r = json.load(f)
  print(f'Total events recorded: {r.get(\"total_events\")}')
  qg = r.get('quality_gates', {})
  for name, data in qg.items():
    print(f'  {name}: {data.get(\"status\")} (score={data.get(\"measured_value\")})')
  stages = [s.get('data',{}).get('state','?') for s in r.get('task_states',[])]
  print(f'Stages: {\" -> \".join(stages)}')
except Exception as e:
  print(f'Report error: {e}')
" 2>/dev/null || echo "(report not ready)"

echo ""
echo "--- Memory DB ---"
sqlite3 ~/.lcosr/memory.db "SELECT id, object_type, source_robot, confidence, affordances, risk_level FROM objects;" 2>/dev/null || echo "(no objects)"

ELAPSED=$(( $(date +%s) - SCRIPT_START ))
echo ""
echo -e "${GREEN}====================================================${NC}"
echo -e "${GREEN}  Demo completed in ${ELAPSED}s${NC}"
echo -e "${GREEN}  Gazebo + RViz windows should still be open${NC}"
echo -e "${GREEN}  Close them manually or press Ctrl+C${NC}"
echo -e "${GREEN}====================================================${NC}"

# Keep running so windows stay open
echo ""
echo "Press Ctrl+C to stop all processes and close windows."
wait
