#!/usr/bin/env python3
"""
TASK 1 - FIND THE SURVIVORS            Aeromodelling Club IIT BHU

THE PROBLEM IN ONE LINE
    Input : a photo of the town taken from above.
    Output: a list saying WHERE each survivor is and HOW badly hurt they are.

        [{"cell": "H3", "kind": "critical"}, {"cell": "L4", "kind": "stable"}, ...]

    RED jacket    -> "critical"   (3 of them)
    YELLOW jacket -> "stable"     (4 of them)

THE PLAN (a "pipeline": each step feeds the next)

    photo (BGR) --step 1--> HSV photo --step 2--> mask (black and white)
                --step 3--> centre of each white patch --step 4--> grid cell + kind

WHAT YOU WRITE:  to_hsv (1), red_mask (2a), yellow_mask (2b), blob_centres (3).
Step 4 is already written. Do them in order, and test after each one.

COMMANDS (run "source ~/wintercamp_26_ros2/env.sh" and "cd tasks/task1" first)
    python3 check_task1.py                           how many survivors did you find?
    python3 task1.py --debug practice/seed_11.png    save pictures of your masks

USING AI?  You may ask it to explain things.  Ask about ONE function at a time, and do not move on until you
can explain every line in your own words: your screen recording asks you to.  Code that you cannot explain
is also code that you cannot fix when it fails on the hidden image.
"""
import sys

import cv2                      # OpenCV: the computer vision library
import numpy as np              # NumPy: arrays of numbers

from rescue_core.grid import pixel_to_cell   # pixel (x, y) -> "E4"


# ===========================================================================
# BACKGROUND: what IS an image?
# ===========================================================================
# An image is a NumPy array of numbers with shape (height, width, 3).
# Every pixel has 3 numbers from 0 to 255.  OpenCV stores them as Blue, Green, Red ("BGR").
#
#     img = cv2.imread("practice/seed_11.png")
#     print(img.shape)        # (960, 960, 3)
#     print(img[200, 500])    # the pixel at row y=200, column x=500.   NOTE the order: [y, x]


# ===========================================================================
# STEP 1 - change the colour space
# ===========================================================================
# WHY?  In BGR, a red jacket in sun and the same jacket in shadow have very different numbers.
# HSV describes a colour the way people do:
#     H  hue         WHICH colour            0..179   (a colour wheel: red, yellow, green, blue, ... red)
#     S  saturation  how VIVID it is         0..255   (0 = grey, 255 = pure colour)
#     V  value       how BRIGHT it is        0..255   (0 = black)
# A shadow mostly changes V, while H stays nearly the same.
def to_hsv(image_bgr):
    """Convert a BGR image to HSV.

    Receives : image_bgr, array of shape (height, width, 3)
    Returns  : an array of the SAME shape, but the 3 numbers are now H, S, V
    Look up  : cv2.cvtColor  (it needs the image and a "conversion code": find the one for BGR to HSV)
    """
    # TODO 1: write one line that converts and returns the image.
    #         Then delete the "raise" line below.
    raise NotImplementedError("TODO 1: to_hsv")

    # CHECK YOURSELF:  hsv = to_hsv(img);  print(hsv[y, x]) for a pixel on a jacket and one on the ground.


# ===========================================================================
# STEP 2 - make a mask
# ===========================================================================
# A MASK is a black-and-white image of the same width and height:
#     white (255) = "this pixel has the colour I am looking for"
#     black (0)   = "it does not"
#
# cv2.inRange(hsv, lower, upper) makes one.  lower and upper are arrays of 3 numbers [H, S, V].
# A pixel becomes white only if ALL THREE of its numbers lie between lower and upper.
#
# HOW TO CHOOSE THE NUMBERS (this is the real work, do it by experiment):
#     1. open a practice photo and note the position (x, y) of a few jacket pixels
#     2. print hsv[y, x] for them, and also for ground, trees, roofs and the landing pad
#     3. pick limits that include the jackets and exclude everything else
#     4. run with --debug, open the mask picture, adjust ONE number, repeat
def red_mask(hsv):
    """Return a mask that is white on RED pixels.

    Receives : hsv, the image from step 1
    Returns  : a 2-D array (height, width) containing only 0 and 255

    THE TRICK WITH RED: hue is a circle, and red sits where it joins:  ...170-179 | 0-10...
    One inRange call cannot cover both ends.  So:
        mask for the low end   +   mask for the high end   ->  combine: white if EITHER is white
    Look up  : cv2.inRange, cv2.bitwise_or, np.array
    """
    # TODO 2a: (i)  make the low-hue mask
    #          (ii) make the high-hue mask
    #          (iii) combine them and return the result
    raise NotImplementedError("TODO 2a: red_mask")


def yellow_mask(hsv):
    """Return a mask that is white on YELLOW survivors.

    Yellow is in the middle of one part of the hue circle, so ONE range is enough.
    THE TRAP: dry ground is brownish yellow and has almost the same HUE as the jackets.
    QUESTION: compare your printed numbers.  Which of H, S or V is clearly different between
    a jacket and the ground?  Use that one to separate them.
    """
    # TODO 2b: make the mask and return it
    raise NotImplementedError("TODO 2b: yellow_mask")


# ===========================================================================
# STEP 3 - from white patches to points
# ===========================================================================
# A mask only says which pixels are white.  We want ONE point for each survivor.
#     * A "contour" is the outline of one white patch.      cv2.findContours
#     * Its area tells how big it is.                        cv2.contourArea
#     * Its centre can be found with "moments" (m10/m00, m01/m00) or from its bounding box.
#                                                            cv2.moments  or  cv2.boundingRect
#     * Real masks are noisy: tiny dots, or holes inside a patch.
#       "Opening" removes dots, "closing" fills holes.       cv2.morphologyEx with a small kernel
def blob_centres(mask, min_area=150):
    """Find the centre of every big enough white patch.

    Receives : mask       a mask from step 2
               min_area   patches with fewer pixels than this are noise: ignore them
    Returns  : a list of (x, y) pixel positions, for example [(425, 200), (812, 310)]
               (an empty list [] if there is nothing)
    """
    # TODO 3, in plain words:
    #   1. clean the mask (open and/or close)
    #   2. find the outlines of the white patches (only the outer ones are needed)
    #   3. make an empty list
    #   4. for each outline: if its area is at least min_area, work out its centre (x, y)
    #      and add it to the list.  Careful: never divide by zero.
    #   5. return the list
    raise NotImplementedError("TODO 3: blob_centres")

    # THINK: what happens if min_area is much too small?  Much too large?  Try both.


# ===========================================================================
# STEP 4 - put it together (ALREADY WRITTEN: read it and understand it)
# ===========================================================================
def find_survivors(image_bgr):
    """Return a list like [{"cell": "H5", "kind": "critical"}, ...]."""
    hsv = to_hsv(image_bgr)                                   # step 1
    found = []                                                # the answer we are building
    # go through the two colours: each pair is (what it means, its mask from step 2)
    for kind, mask in (("critical", red_mask(hsv)), ("stable", yellow_mask(hsv))):
        for (x, y) in blob_centres(mask):                     # step 3: one point per patch
            cell = pixel_to_cell(x, y)                        # pixel position -> grid cell such as "E4"
            if cell is not None:                              # None means: outside the grid
                found.append({"cell": cell, "kind": kind})    # a dictionary describing one survivor
    return found


# ===========================================================================
# STEP 5 - the hidden image
# ===========================================================================
# Mentors run your code on a photo you have never seen, with dust haze and shadows.
# Compare printed HSV values in practice/seed_16_haze.png with a clear photo:
#     Which of H, S, V changed most?  Are any of your limits too tight now?


# --- helper for looking at your masks (already written) ----------------------
def _debug(path):
    img = cv2.imread(path)
    hsv = to_hsv(img)
    cv2.imwrite("debug_red_mask.png", red_mask(hsv))
    cv2.imwrite("debug_yellow_mask.png", yellow_mask(hsv))
    for s in find_survivors(img):
        print(s)
    print("saved debug_red_mask.png and debug_yellow_mask.png")


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--debug":
        _debug(sys.argv[2])
    else:
        print(__doc__)

# ===========================================================================
# BEFORE YOU SUBMIT - can you answer these without looking anything up?
#   1. What do the three numbers of an HSV pixel mean?
#   2. Why does red need two ranges and yellow only one?
#   3. How did you stop the ground being counted as a survivor?
#   4. What does min_area protect you from?
# ===========================================================================
