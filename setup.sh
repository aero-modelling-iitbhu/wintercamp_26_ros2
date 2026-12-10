#!/usr/bin/env bash
# One-command setup for Ubuntu 22.04 (x86_64 or ARM64) with ROS 2 Humble already installed.
# Usage:  bash setup.sh
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"

if [ ! -f /opt/ros/humble/setup.bash ]; then
  echo "ROS 2 Humble not found in /opt/ros/humble. Install it first." >&2; exit 1
fi

echo "== system packages"
sudo apt-get update
sudo apt-get install -y python3-pip python3-tk libegl1 libgl1 libglfw3 python3-colcon-common-extensions

echo "== python packages (pinned)"
python3 -m pip install --user -r "$HERE/requirements.txt"
# Make rescue_core importable with a .pth file ("pip install --user -e" fails with Ubuntu 22.04's own pip)
SITE="$(python3 -m site --user-site)"
mkdir -p "$SITE"
echo "$HERE" > "$SITE/rescue_core.pth"

echo "== build the ROS 2 packages"
set +u   # ROS setup scripts use unset variables
source /opt/ros/humble/setup.bash
set -u
( cd "$HERE/ros_ws" && colcon build )

echo "== check"
python3 - <<'PY'
import numpy, mujoco, cv2, matplotlib
print("numpy", numpy.__version__, "| mujoco", mujoco.__version__, "| opencv", cv2.__version__)
assert int(numpy.__version__.split(".")[0]) < 2, "NumPy 2 detected - ROS 2 Humble needs NumPy < 2"
import rescue_core; print("rescue_core OK")
PY

echo
echo "Done.  Add this to your ~/.bashrc, then open a new terminal:"
echo "  source /opt/ros/humble/setup.bash"
echo "  source $HERE/ros_ws/install/setup.bash"
