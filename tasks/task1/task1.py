#!/usr/bin/env python3
"""
TASK 1 - FIND THE SURVIVORS            Aeromodelling Club IIT BHU

An earthquake has hit the town.  The overhead drone photo shows 7 survivors:
  * CRITICAL survivors  -> RED jacket, waving arms, red ring     (3 of them)
  * STABLE   survivors  -> YELLOW jacket, arms down, yellow ring (4 of them)

Your job: write find_survivors() so it returns, for every survivor you find,
the grid cell it is standing in and whether it is critical or stable.

Grid:  columns A..L (left -> right), rows 1..12 (top -> bottom).  Example: "E4".

Run your solution on the practice images:
    python3 check_task1.py

Work through the steps below - each step has a small TODO.  Use
    python3 task1.py --debug practice/seed_11.png
to save debug_*.png images that show what your code "sees".
"""
import sys

import cv2
import numpy as np

from rescue_core.grid import pixel_to_cell   # pixel (x, y) -> "E4"


# ---------------------------------------------------------------------------
# STEP 1 - Colour space.  Colours are easier to separate in HSV than in BGR.
#   H = hue (the "colour"), S = saturation (how vivid), V = value (brightness).
#   In OpenCV: H runs 0..179, S and V run 0..255.  Red wraps around: it lives
#   near H=0 AND near H=179.
# ---------------------------------------------------------------------------
def to_hsv(image_bgr):
    # TODO 1: convert the BGR image to HSV and return it.   (cv2.cvtColor)
    raise NotImplementedError("TODO 1: to_hsv")


# ---------------------------------------------------------------------------
# STEP 2 - Mask.  A mask is a black/white image: white where the pixel has
#   the colour you want.  Hint: cv2.inRange(hsv, lower, upper)
#   Tip: click pixels in an image viewer, or print hsv[y, x], to find numbers.
#   Remember - the terrain is brown/grey/olive and the trees are green.  Survivors are far more VIVID.
# ---------------------------------------------------------------------------
def red_mask(hsv):
    # TODO 2a: return a mask of the RED pixels (remember red wraps around H=0)
    raise NotImplementedError("TODO 2a: red_mask")


def yellow_mask(hsv):
    # TODO 2b: return a mask of the YELLOW pixels.  Careful: the dry ground is a dull
    #          yellow-brown too - it has almost the same hue, but it is far less VIVID.
    #          (Which of H, S, V tells yellow survivors apart from dusty ground?)
    raise NotImplementedError("TODO 2b: yellow_mask")


# ---------------------------------------------------------------------------
# STEP 3 - Blobs.  Turn a mask into a list of blob centres.
#   Hint: cv2.findContours, cv2.contourArea (ignore tiny specks), cv2.moments
#   or cv2.boundingRect to get the centre.  A little cv2.morphologyEx (open /
#   close) helps remove noise.
# ---------------------------------------------------------------------------
def blob_centres(mask, min_area=150):
    # TODO 3: return a list of (x, y) pixel centres, one per blob.
    raise NotImplementedError("TODO 3: blob_centres")


# ---------------------------------------------------------------------------
# STEP 4 - Put it together.
# ---------------------------------------------------------------------------
def find_survivors(image_bgr):
    """Return a list like [{"cell": "H5", "kind": "critical"}, ...]."""
    hsv = to_hsv(image_bgr)
    found = []
    for kind, mask in (("critical", red_mask(hsv)), ("stable", yellow_mask(hsv))):
        for (x, y) in blob_centres(mask):
            cell = pixel_to_cell(x, y)         # TODO 4: nothing to write here,
            if cell is not None:               # but read it and understand it!
                found.append({"cell": cell, "kind": kind})
    return found


# ---------------------------------------------------------------------------
# STEP 5 (the hidden image!)  Mentors will test your code on a DIFFERENT image
# with dust haze and long shadows.  Colours look duller there.  If your numbers
# are too tight, you will miss survivors.  How can you make the masks more
# robust?  (Hint: look at how S changes under haze; don't depend on exact V.)
# ---------------------------------------------------------------------------

def _debug(path):
    img = cv2.imread(path)
    hsv = to_hsv(img)
    cv2.imwrite("debug_red_mask.png", red_mask(hsv))
    cv2.imwrite("debug_yellow_mask.png", yellow_mask(hsv))
    out = img.copy()
    for s in find_survivors(img):
        print(s)
    cv2.imwrite("debug_result.png", out)
    print("saved debug_red_mask.png, debug_yellow_mask.png")


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--debug":
        _debug(sys.argv[2])
    else:
        print(__doc__)
