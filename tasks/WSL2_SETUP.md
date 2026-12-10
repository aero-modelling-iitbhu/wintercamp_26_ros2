# Setup on Windows (WSL2), without dual booting

**Aeromodelling Club, IIT BHU: Week 2: ROS 2**

Use this if you can't install Ubuntu alongside Windows, for example because your disk is nearly full.
WSL2 runs Ubuntu inside Windows. You don't repartition your disk.

It needs about 5 to 7 GB of disk space (an estimate). Keep a few GB free on top of this for Windows updates.

## Check your laptop first

1. Press `Win + R`, type `winver`. You need **Windows 11**, or **Windows 10 build 19044 or newer** (needed for
   Linux windows to appear).
2. Open Task Manager → Performance → CPU. It should say **Virtualization: Enabled**.
   If it says Disabled, turn it on in the BIOS (Intel VT-x or AMD-V / SVM).
   **If BitLocker is on, save your recovery key before changing anything in the BIOS.**
3. You need administrator rights and, ideally, 8 GB of RAM.

If your laptop fails these checks, ask the mentors.

## Install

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

### 4. Check the setup

In an Ubuntu terminal:

    source ~/wintercamp_26_ros2/env.sh
    ros2 pkg list | grep rescue
    python3 -c "import numpy, mujoco, cv2, rescue_core; print('rescue_core OK')"

You should see `rescue_msgs`, `rescue_sim` and `rescue_core OK`.

Then check that Linux windows open on your laptop:

    sudo apt install -y x11-apps
    xeyes

A small window with a pair of eyes should appear. Close it. Your setup is complete.

### If no window opens

1. Update your graphics driver.
2. In PowerShell, run `wsl --update` and then `wsl --shutdown`.
3. Open Ubuntu again and run `xeyes` once more.

## Common problems

### `setup.sh` stops with `subprocess-exited-with-error`

You have an older copy of the project. Update it and run the setup again:

    cd ~/wintercamp_26_ros2
    git pull
    bash setup.sh

### `ros2: command not found`

The terminal hasn't loaded ROS 2 yet. Run:

    source ~/wintercamp_26_ros2/env.sh

To load it automatically in every new terminal, run these **once**:

    echo 'source /opt/ros/humble/setup.bash' >> ~/.bashrc
    echo 'source ~/wintercamp_26_ros2/ros_ws/install/setup.bash' >> ~/.bashrc

If it still fails:

- Check that you are in the Ubuntu window. A prompt starting with `PS C:\` is PowerShell.
- Run `ls /opt/ros/humble/setup.bash`. If it says "No such file", repeat step 2, then run `bash setup.sh`.

## Stuck?

Send the mentors a screenshot of the full error, your `winver` number, and which step you were on.

## Removing WSL2 Ubuntu

`wsl --unregister Ubuntu-22.04` frees the space but **deletes everything inside Ubuntu**.
Copy your code and result files out first.
