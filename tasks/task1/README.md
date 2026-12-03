# Task 1: Find the Survivors (Computer Vision)

**Aeromodelling Club, IIT BHU: Drone Rescue Camp**

## The story
An earthquake has hit a town. Your drone has taken a photo from above. Somewhere in it are **7 survivors**.
Before anyone can be rescued, you have to find them and say who needs help first.

![The town seen from above](practice/seed_11.png)

## What you have to do
Write Python code (using **OpenCV**) that looks at such a photo and reports, for every survivor:
- **where** they are, as a grid cell such as `E4`, and
- **how badly hurt** they are: `critical` or `stable`.

| In the picture | Meaning | Your code calls it | How many |
|---|---|---|---|
| **Red** jacket, waving arms, red ring | badly hurt, rescue first | `"critical"` | 3 |
| **Yellow** jacket, arms down, yellow ring | safe for now | `"stable"` | 4 |

Everything else (roads, ground, grass, cracks, buildings, rubble, the **H** landing pad) is **not** a survivor.

### The grid
Columns are letters **A to L** from left to right. Rows are numbers **1 to 12** from top to bottom.
In the picture above, the red survivor next to the building near the top is in cell **H3**.

### What your answer looks like
`find_survivors(image)` must return a list like this:

    [{"cell": "H3", "kind": "critical"},
     {"cell": "L4", "kind": "stable"},
     ...]

## The file you edit
**Only one file: `tasks/task1/task1.py`.**

It is already half written. You fill in the TODOs:

| Step | Function | What you write | Useful OpenCV tools |
|---|---|---|---|
| 1 | `to_hsv` | convert the image from BGR to HSV colour space | `cv2.cvtColor` |
| 2a | `red_mask` | a black-and-white image that is white where the pixel is **red** | `cv2.inRange`, `cv2.bitwise_or` |
| 2b | `yellow_mask` | the same for **yellow** | `cv2.inRange` |
| 3 | `blob_centres` | the centre of every white patch in a mask, ignoring tiny specks | `cv2.morphologyEx`, `cv2.findContours`, `cv2.contourArea`, `cv2.moments` |

Step 4, `find_survivors`, which joins these together and turns pixels into grid cells, is already written.
Read it and make sure you understand it. Do not change the other files.

## What you will learn
- how a computer stores a picture, and why **HSV** is easier than BGR for picking out colours
- **thresholding** to make a mask
- cleaning a noisy mask
- finding shapes (**contours**) and their centres
- converting a position in pixels into a position on a map
- writing vision code that still works when the picture gets worse

## Setup (do this once)
You need **Ubuntu 22.04** with **ROS 2 Humble** already installed.

    sudo apt update
    sudo apt install -y git
    cd ~
    git clone https://github.com/aero-modelling-iitbhu/wintercamp_26_ros2.git
    cd wintercamp_26_ros2
    bash setup.sh
    python3 set_name.py            # type your full name: it goes into your result file

## Run and check your code
In every new terminal first run:

    source ~/wintercamp_26_ros2/env.sh
    cd tasks/task1

Then:

    python3 check_task1.py                          # test on all practice images
    python3 check_task1.py practice/seed_11.png     # test on one image

Until you finish the TODOs it says `Not finished yet` and names the next one.
After that, **read the hints in the terminal**: for each image it shows how many you found, and lists the survivors you
missed, labelled wrongly, or reported where there is nobody.

To **see** what your code sees:

    python3 task1.py --debug practice/seed_11.png

This saves `debug_red_mask.png` and `debug_yellow_mask.png`. Open them. In a good mask only the survivors are white.

### Tips
- In OpenCV, hue (H) runs from 0 to 179, while saturation (S) and brightness (V) run from 0 to 255.
- Red sits at **both ends** of the hue scale.
- Print `hsv[y, x]` for a pixel on a survivor and one on the ground, and compare the three numbers.
- The dry ground has a hue close to yellow. Which of H, S or V separates it from a yellow jacket?
- Change one number at a time and look at the mask again.

## The challenge: a hidden image
Your code is also run on a photo **you have never seen**, with dust haze and shadows. There is one hazy example to
practise on:

![A hazy photo](practice/seed_16_haze.png)

So do not write cell names into your code, and do not make your colour limits so tight that they only work on clear
photos.

## What a good solution does
- finds all 7 survivors on **every** practice image, including the hazy one
- labels each one correctly
- reports **no false alarms**

## What to submit
1. `task1.py`
2. `result_1_<your name>.json`, found in the `results` folder. It is written when you run `python3 check_task1.py`
   on all the images.
3. a screen recording in which you run the check and explain in your own words:
   - Why did you use HSV instead of BGR?
   - How did you separate yellow survivors from the ground?
   - What did haze change, and how does your code cope with it?

## Rules
Write your own code. Do not hard-code answers. Do not edit the result file.
