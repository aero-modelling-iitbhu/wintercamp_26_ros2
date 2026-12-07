"""Find the student's Task 2b gains (used by Task 3 and Task 3b)."""
from __future__ import annotations

import glob
import json
import os

from .results import ROOT

SAVED = os.path.join(ROOT, "tasks", "task3", "saved_gains.json")


def find_gains(path=None):
    """(gains, file they came from): saved_gains.json, else the newest result_2b file."""
    if path is None:
        path = SAVED
        if not os.path.exists(path):
            found = [f for d in (ROOT, os.path.join(ROOT, "results"))
                     for f in glob.glob(os.path.join(d, "result_2b_*.json"))]
            if not found:
                return None, None
            path = max(found, key=os.path.getmtime)
    if not os.path.exists(path):
        return None, None
    with open(path) as f:
        data = json.load(f)
    data = data.get("gains", data)                      # a result file keeps them under "gains"
    if not {"x", "y"} <= set(data):
        return None, None
    return data, path
