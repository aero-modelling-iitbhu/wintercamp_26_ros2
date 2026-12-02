# Source this in EVERY new terminal, from anywhere:   source ~/wintercamp_26_ros2/env.sh
_HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
set +u
source /opt/ros/humble/setup.bash
[ -f "$_HERE/ros_ws/install/setup.bash" ] && source "$_HERE/ros_ws/install/setup.bash" \
  || echo "ros_ws is not built yet: run  bash setup.sh  first"
export PYTHONPATH="$_HERE:${PYTHONPATH:-}"
export RESCUE_ROOT="$_HERE"
cd "$_HERE"
