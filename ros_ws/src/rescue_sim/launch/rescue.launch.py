import os

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.conditions import IfCondition
from launch.substitutions import LaunchConfiguration, PythonExpression
from launch_ros.actions import Node


def generate_launch_description():
    task = LaunchConfiguration("task")
    return LaunchDescription([
        DeclareLaunchArgument("task", default_value="2a", description="2a | 2b1 | 2b2 | 2b3"),
        DeclareLaunchArgument("controller_file", default_value=os.path.expanduser(
            "~/rescue_sim/tasks/task2/pid_controller.py")),
        DeclareLaunchArgument("viewer", default_value="true"),
        DeclareLaunchArgument("tuner", default_value="true"),
        Node(package="rescue_sim", executable="sim_node", output="screen",
             parameters=[{"task": task, "viewer": LaunchConfiguration("viewer")}]),
        Node(package="rescue_sim", executable="controller_node", output="screen",
             parameters=[{"controller_file": LaunchConfiguration("controller_file"),
                          "axes": PythonExpression(["'z' if '", task, "' == '2a' else 'xy'"])}]),
        Node(package="rescue_sim", executable="tuner", output="screen",
             condition=IfCondition(LaunchConfiguration("tuner")),
             parameters=[{"task": task}]),
    ])
