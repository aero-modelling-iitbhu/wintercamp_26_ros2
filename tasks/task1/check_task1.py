#!/usr/bin/env python3
"""Check your Task 1 solution against the practice images.

    python3 check_task1.py                 # all practice images
    python3 check_task1.py practice/seed_11.png

Shows what your code found on each practice image.  (There are no automatic points:
mentors look at your result file, your code and your video, and also run your code on
a hidden image.)
"""
import glob
import importlib.util
import json
import os
import sys

import cv2

from rescue_core.results import write_result
from rescue_core.scoring import compare_task1

HERE = os.path.dirname(os.path.abspath(__file__))


def load_student_module(path=None):
    path = path or os.path.join(HERE, "task1.py")
    spec = importlib.util.spec_from_file_location("student_task1", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def run(image_path, truth_path, mod):
    img = cv2.imread(image_path)
    with open(truth_path) as f:
        truth = json.load(f)["survivors"]
    answer = mod.find_survivors(img)
    return compare_task1(truth, answer)


def main():
    mod = load_student_module()
    images = sys.argv[1:] or sorted(glob.glob(os.path.join(HERE, "practice", "seed_*.png")))
    per_image = {}
    for img in images:
        truth = img.replace(".png", ".json")
        try:
            res = run(img, truth, mod)
        except NotImplementedError as e:
            print(f"\n  Not finished yet -> {e}")
            return
        per_image[os.path.basename(img)] = {k: res[k] for k in
                                            ("correct", "total", "missed", "missed_critical", "wrong_kind", "false_alarms")}
        print(f"{os.path.basename(img)}: found {res['correct']}/{res['total']} correctly   "
              f"missed {res['missed']}   wrong label {res['wrong_kind']}   false alarms {res['false_alarms']}")
        for m in res["messages"]:
            print("    -", m)
    if len(images) > 1:                        # full practice run -> result file
        path = write_result("1", {"practice": per_image,
                                  "note": "practice images only - mentors also run your code on a hidden image"},
                            files={"task1.py": os.path.join(HERE, "task1.py")})
        print(f"\nRESULT FILE written: {path}\nSend it to the mentors with your task1.py and a screen recording.")


if __name__ == "__main__":
    main()
