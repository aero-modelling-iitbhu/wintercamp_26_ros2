# ROS 2 Basics: What You Need for the Whole Week

**Aeromodelling Club, IIT BHU: Drone Rescue Camp**

You do not need to know ROS 2 before the camp. This sheet explains every ROS 2 idea you meet in Tasks 2 and 3b, in the
order you meet them. Tasks 1 and 3a use plain Python, so you can skip this sheet until Task 2.

| When | What you do with ROS 2 |
|---|---|
| Task 2a, 2b | **Run** three programs and watch them talk. You write no ROS code. |
| Task 3b (optional) | **Write** one ROS 2 node: a publisher, a subscriber and a state machine. |

---

## 1. What is ROS 2?
ROS 2 (Robot Operating System 2) is not an operating system. It is a set of tools and rules that lets many small programs
work together as one robot.

A real drone has many jobs: reading sensors, controlling motors, planning a route, talking to a ground station. Instead of
one huge program, each job is a small program, and ROS 2 lets them send each other information.

The same idea runs through our camp:

    sim_node  ◄────►  controller_node  ◄────►  mission_node (3b)
    the world         the PID controller        the pilot

## 2. The four words to know

| Word | Meaning | In our camp |
|---|---|---|
| **node** | one program doing one job | `sim_node`, `controller_node`, `tuner`, `mission_node` |
| **topic** | a named channel that carries messages | `/drone/state` |
| **message** | one piece of information sent on a topic, with named fields | a `DroneState` with `x`, `y`, `z`... |
| **package** | a folder of nodes and messages that is built and installed together | `rescue_sim`, `rescue_msgs` |

### Publish and subscribe
A node that **publishes** to a topic sends messages. A node that **subscribes** to it receives them.

- The sender does not know who is listening. The receiver does not know who sent it.
- Many nodes can publish to, or subscribe to, the same topic.
- Messages arrive whenever the publisher sends them. Your code does not wait for them: it is **called** when one arrives.

A radio is a good picture: the station broadcasts on a frequency (the topic), and anyone tuned in hears it.

## 3. The topics of our camp

    sim_node ──/drone/state──────────► controller_node ──/drone/rc_command──► sim_node
                                          ▲
    tuner ──────/pid/gains────────────────┘            (Task 2: the sliders)

    mission_node ──/mission/waypoint──► sim_node       (Task 3b)

| Topic | Message type | Who publishes | Who listens | What it carries |
|---|---|---|---|---|
| `/drone/state` | `DroneState` | sim_node | controller, tuner, mission_node | position `x y z`, targets, battery, status, time |
| `/drone/rc_command` | `RCCommand` | controller_node | sim_node | `roll pitch yaw throttle`, 1000 to 2000, 1500 = neutral |
| `/pid/gains` | `PIDGains` | tuner | controller, sim_node | the slider values: `axis kp ki kd stage` |
| `/pid/debug` | `PIDDebug` | controller_node | tuner | the P, I, D parts and the output, for the graph |
| `/sim/event` | `String` | any | sim_node, controller, tuner | commands like `practice`, `test`, `reset`, `shutdown` |
| `/sim/info` | `String` | sim_node | tuner | short messages shown to you |
| `/mission/waypoint` | `Waypoint` | **your mission_node** | sim_node | `x y z speed`: "fly there" (3b) |
| `/mission/info` | `String` (JSON text) | sim_node | mission_node | home cell, no-fly cells, photo file (3b) |
| `/mission/rescued` | `String` (JSON text) | sim_node | mission_node | one message per rescued survivor (3b) |

The control loop of Task 2 runs 50 times a second: `sim_node` publishes the state, `controller_node` computes the PID
output and publishes an RC command, and `sim_node` moves the drone with it.

### Message types
A message type is a list of named, typed fields. Look at one:

    ros2 interface show rescue_msgs/msg/Waypoint

    float32 x
    float32 y
    float32 z
    float32 speed

In Python you fill the fields of a message object and publish it. Message types for numbers are `float32`, `int32`, `bool`,
and `string`.

---

## 4. Running ROS 2: the terminal part

### Every terminal needs the environment
ROS 2 only works in a terminal where it has been "sourced". Our `env.sh` does it for you:

    source ~/wintercamp_26_ros2/env.sh

Do this in **every new terminal**. If you see `Package 'rescue_sim' not found`, you forgot it.

### One node per terminal
Each node is a program that keeps running. You start one in each terminal:

    ros2 run <package> <node> --ros-args -p <name>:=<value>

For example:

    ros2 run rescue_sim sim_node --ros-args -p task:=2b -p viewer:=true

| Part | Meaning |
|---|---|
| `ros2 run` | start a node |
| `rescue_sim` | the package it lives in |
| `sim_node` | the node |
| `--ros-args -p task:=2b` | a **parameter**: a setting passed to the node (no spaces around `:=`) |

Stop a node with **Ctrl+C**.

### Parameters
A parameter is a named setting of one node, such as `task`, `viewer`, or `level`. The node reads it when it starts. This
is how the same `sim_node` can run Task 2a, 2b or 3b.

### Building (once)
Our messages and nodes must be compiled and installed once, and again after you `git pull` new versions:

    cd ~/wintercamp_26_ros2/ros_ws
    source /opt/ros/humble/setup.bash
    colcon build

`colcon` is the ROS 2 build tool. You do not run it again each time you start a terminal.

---

## 5. The `ros2` commands for looking around
Open an extra terminal (with `env.sh`) while the other programs run. These commands are your eyes:

| Command | What it shows |
|---|---|
| `ros2 node list` | which nodes are running |
| `ros2 topic list` | which topics exist |
| `ros2 topic echo /drone/state` | the messages arriving, live (Ctrl+C to stop) |
| `ros2 topic hz /drone/state` | how many messages per second: should be about 50 |
| `ros2 topic info /drone/state` | the type, and how many publishers and subscribers |
| `ros2 interface show rescue_msgs/msg/DroneState` | the fields of a message type |
| `ros2 param list /sim_node` | the parameters of a node |

**When something does not work, run `ros2 node list` and `ros2 topic list` first.** Most problems are "a node is not
running" or "two things use different topic names".

### Test a node by hand
You can publish a message from the terminal. This asks the 3b simulator to fly to a point:

    ros2 topic pub --once /mission/waypoint rescue_msgs/msg/Waypoint "{x: 0.0, y: 0.0, z: 1.5, speed: 0.5}"

---

## 6. Writing a node in Python (Task 3b)
You use **rclpy**, the Python library of ROS 2. Every node has the same skeleton.

```python
import rclpy
from rclpy.node import Node
from std_msgs.msg import String


class MyNode(Node):                                   # a node is a class that inherits from Node
    def __init__(self):
        super().__init__("my_node")                   # the name of the node
        # a PUBLISHER:   create_publisher( message type , topic , queue size )
        self.pub = self.create_publisher(String, "/hello", 10)
        # a SUBSCRIPTION: create_subscription( message type , topic , function to call , queue size )
        self.create_subscription(String, "/hello", self.on_hello, 10)
        # a TIMER: call a function again and again
        self.create_timer(1.0, self.say_hello)        # once a second

    def say_hello(self):
        msg = String()                                # make a message
        msg.data = "hi"                               # fill its fields
        self.pub.publish(msg)                         # send it

    def on_hello(self, msg):                          # called for EVERY message that arrives
        self.get_logger().info(f"heard: {msg.data}")  # print with the ROS logger


def main():
    rclpy.init()                                      # start ROS
    node = MyNode()
    rclpy.spin(node)                                  # keep running, calling your functions as events arrive
    rclpy.shutdown()


main()
```

Save it as `hello.py`, run `python3 hello.py` in a terminal with `env.sh`, and in another terminal run
`ros2 topic echo /hello`.

### The ideas in that code

| Idea | What to remember |
|---|---|
| `class MyNode(Node)` | your node is a class; set everything up in `__init__` |
| `create_publisher(Type, "/topic", 10)` | the `10` is the queue size: keep it |
| `create_subscription(Type, "/topic", function, 10)` | `function(msg)` is called for each message |
| `rclpy.spin(node)` | keeps the program alive. **Your functions run only while it spins.** |
| `create_timer(seconds, function)` | runs a function regularly |
| `get_logger().info("text")` | printing the ROS way (also `.warn`, `.error`) |
| `msg.field = value` | fill a message; use `float(...)` for number fields |

**Callbacks.** A function you write but ROS calls (like `on_hello`) is a **callback**. You never call it yourself. This is
the big change from normal scripts: you do not write "do A, then B, then C". You write "**when** a message arrives, do
this".

### Time in simulation
Use the time **inside the messages** (`s.time` in `DroneState`), not the computer's clock. The simulator may run a little
slower than real time, and then a wall-clock timer would be wrong.

---

## 7. State machines (Task 3b)
Your mission node must remember what it is doing. A **state machine** is a variable (`self.state`) plus rules for changing
it. Each time a `/drone/state` message arrives, you look at the current state and decide.

    IDLE ──► TAKEOFF ──► GO ──► HOVER ──► GO ──► ... ──► HOME ──► LAND
                         ▲_______|

| State | Do | Move on when |
|---|---|---|
| IDLE | send the takeoff waypoint | straight away |
| TAKEOFF | wait | the drone is high enough |
| GO | wait | the drone is close to the stop |
| HOVER | wait | the survivor is rescued (or a time limit passes) |
| HOME | wait | the drone is close to the home pad |
| LAND | wait | the simulator reports the end |

In code it is a chain of `if self.state == "GO": ...` blocks inside the state callback. The three decisions you write are
all of the form "is the drone close enough?" or "has enough time passed?", followed by a new waypoint and a new state.

---

## 8. Common errors

| Message or symptom | Likely cause |
|---|---|
| `Package 'rescue_sim' not found` | you did not run `source ~/wintercamp_26_ros2/env.sh` in this terminal |
| `ros2: command not found` | the same |
| `ModuleNotFoundError: rclpy` or `rescue_msgs` | the same, or `colcon build` was not done |
| nothing happens, no error | `ros2 node list`: is every program running? are the topic names spelled the same? |
| two programs behave strangely | an **old** node is still running: close old terminals, or `pkill -f controller_node` |
| `ros2 topic echo` shows nothing | the publisher is not running, or the topic name is wrong (check `ros2 topic list`) |
| `AttributeError: ... has no attribute 'wp_pub'` | you subscribed before creating the publisher, or never created it |
| `TypeError: ... must be of type float` | wrap the value: `msg.x = float(x)` |
| your callback never runs | `rclpy.spin(node)` is missing, or the subscription line has the wrong topic or type |
| works for you but not on another laptop | they ran `git pull` but not `colcon build` |

### Other computers on the same network
ROS 2 nodes find each other automatically, including on **other computers in the same room**. If your terminals behave
strangely, a neighbour may be publishing on the same topics. Give your terminals a private number (the same in every one of
your terminals), for example:

    export ROS_DOMAIN_ID=37

---

## 9. Words in one place

| Word | Meaning |
|---|---|
| node | one running program in the ROS 2 system |
| topic | a named channel for messages |
| message | one piece of data, with named fields and a type |
| publisher / subscriber | sends / receives on a topic |
| callback | your function that ROS calls when something happens |
| spin | the loop that waits for events and calls your callbacks |
| parameter | a setting given to a node when it starts |
| package | a folder of nodes and messages built together |
| `colcon build` | compiles and installs the packages |
| `source` | loads the ROS 2 environment into the terminal |
| rclpy | the Python library for ROS 2 |

## Watch
- [Create a ROS2 Node with Python, ROS2 Humble Tutorial 6](https://www.youtube.com/watch?v=EnkW5L-nZRw): your first node (section 6)
- [How to Create a ROS 2 Python Publisher and Subscriber](https://www.youtube.com/watch?v=Oz3LTRgRvtU): the same pattern as our example.
  Some videos use other ROS 2 versions, so if a command fails, trust this sheet.
- [ROS2 Tutorial, ROS2 Humble, 2h50 Crash Course](https://m.youtube.com/watch?v=Gg25GfA456o&pp=ygUJI2ZvY2Fscm9z): long. Watch
  only the parts on nodes, topics, and the publisher and subscriber.

## Read more
- The official tutorials: docs.ros.org, *ROS 2 Humble*, **Beginner: CLI tools** and **Beginner: Client libraries** (the
  publisher and subscriber tutorial is the same pattern as above)

Now go back to your task sheet.
