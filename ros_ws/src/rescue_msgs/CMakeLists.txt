cmake_minimum_required(VERSION 3.8)
project(rescue_msgs)
find_package(ament_cmake REQUIRED)
find_package(rosidl_default_generators REQUIRED)
rosidl_generate_interfaces(${PROJECT_NAME}
  "msg/RCCommand.msg" "msg/DroneState.msg" "msg/PIDGains.msg" "msg/PIDDebug.msg" "msg/Waypoint.msg")
ament_package()
