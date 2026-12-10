# Setup on Windows (WSL2), without dual booting

**Aeromodelling Club, IIT BHU: Week 2: ROS 2**

Use this if you can't install Ubuntu alongside Windows, for example because your disk is nearly full.
WSL2 runs Ubuntu inside Windows. You don't repartition your disk.

| Route | Disk space (estimate) | What you can do |
|---|---|---|
| A. WSL2 + ROS 2 | about 5 to 7 GB | Everything, if the windows open on your laptop |
| B. Plain Windows Python | about 1 GB | Tasks 1, 2 (without the live tuner) and 3 |

Keep a few GB free on top of this for Windows updates.

## Check your laptop first

1. Press `Win + R`, type `winver`. You need **Windows 11**, or **Windows 10 build 19044 or newer** (needed for
   Linux windows to appear).
2. Open Task Manager → Performance → CPU. It should say **Virtualization: Enabled**.
   If it says Disabled, turn it on in the BIOS (Intel VT-x or AMD-V / SVM).
   **If BitLocker is on, save your recovery key before changing anything in the BIOS.**
3. You need administrator rights and, ideally, 8 GB of RAM.

If your laptop fails these checks, use route B.

## Route A: WSL2

### 1. Install Ubuntu 22.04

Open **PowerShell as administrator**:

    wsl --install -d Ubuntu-22.04

Restart if asked. Open **Ubuntu 22.04** from the Start menu and choose a username and password
(nothing appears while you type the password; that is normal).

Then, in PowerShell:

    wsl --update
    wsl --shutdown

If the install stays at 0.0%, run `wsl --install --web-download -d Ubuntu-22.04`.

**All the commands from here on go in the Ubuntu window, not PowerShell.**

### 2. Install ROS 2 Humble

Set the locale and update Ubuntu:

    sudo apt update && sudo apt upgrade -y
    sudo apt install -y locales software-properties-common curl git
    sudo locale-gen en_US en_US.UTF-8
    sudo update-locale LANG=en_US.UTF-8
    sudo add-apt-repository universe -y

Add the ROS 2 package source:

    export ROS_APT_SOURCE_VERSION=$(curl -fsSL -o /dev/null -w '%{url_effective}' https://github.com/ros-infrastructure/ros-apt-source/releases/latest | awk -F/ '{print $NF}')
    curl -L -o /tmp/ros2-apt-source.deb "https://github.com/ros-infrastructure/ros-apt-source/releases/download/${ROS_APT_SOURCE_VERSION}/ros2-apt-source_${ROS_APT_SOURCE_VERSION}.$(. /etc/os-release && echo ${UBUNTU_CODENAME:-${VERSION_CODENAME}})_all.deb"
    sudo dpkg -i /tmp/ros2-apt-source.deb

Install ROS 2. We use the smaller `ros-base` to save space:

    sudo apt update
    sudo apt install -y ros-humble-ros-base ros-dev-tools

### 3. Install the camp project

Clone it inside Ubuntu (your home folder), **not** under `/mnt/c`:

    cd ~
    git clone https://github.com/aero-modelling-iitbhu/wintercamp_26_ros2.git
    cd wintercamp_26_ros2
    bash setup.sh
    python3 set_name.py

`setup.sh` should print `rescue_core OK` near the end.

In **every** new terminal, run:

    source ~/wintercamp_26_ros2/env.sh

To free some space afterwards: `sudo apt clean`

### 4. Test the windows

Open three Ubuntu terminals, run the `source` line in each, then one command per terminal:

    ros2 run rescue_sim sim_node --ros-args -p task:=2a -p viewer:=true
    ros2 run rescue_sim controller_node --ros-args -p task:=2a
    ros2 run rescue_sim tuner --ros-args -p task:=2a

You should see a 3-D window and a tuner window with sliders. Now follow the task sheets as normal.

### If the 3-D window doesn't work

1. Update your graphics driver, then run `wsl --update` and `wsl --shutdown` in PowerShell.
2. Try software rendering (slower). Run this before the `sim_node` command:

       export LIBGL_ALWAYS_SOFTWARE=1

3. Still nothing? Leave out `-p viewer:=true`. You can tune with the sliders and plots alone.

To record your screen, use the Windows recorder.

## Route B: plain Windows Python (no ROS 2)

You can't run the live tuner or Task 3b this way.

1. Install **Python 3.11** from python.org. Newer versions may not work with our packages.
2. On the [project page](https://github.com/aero-modelling-iitbhu/wintercamp_26_ros2), choose
   **Code → Download ZIP** and extract it.
3. Open PowerShell inside that folder:

       py -3.11 -m venv .venv
       .venv\Scripts\python -m pip install -r requirements.txt
       .venv\Scripts\python set_name.py

4. Run the tasks. Start each row from the project folder:

| Task | Commands | File you edit |
|---|---|---|
| 1 | `cd tasks\task1` then `..\..\.venv\Scripts\python check_task1.py` | `task1.py` |
| 2a | `cd tasks\task2` then `..\..\.venv\Scripts\python task2a.py --stage 1` | `gains_2a.json` |
| 2b | `cd tasks\task2` then `..\..\.venv\Scripts\python task2b.py --stage 1` | `gains_2b.json` |
| 3 | `cd tasks\task3` then `..\..\.venv\Scripts\python task3.py --level 1` | `mission.py` |

For Task 2, change the numbers in the gains file, run again, and look at the saved plot image.
Go through stages 1, 2 and 3; only a stage 3 run writes a result file.

## Stuck?

Send the mentors a screenshot of the full error, your `winver` number, and which step you were on.

## Removing WSL2 Ubuntu

`wsl --unregister Ubuntu-22.04` frees the space but **deletes everything inside Ubuntu**.
Copy your code and result files out first.
