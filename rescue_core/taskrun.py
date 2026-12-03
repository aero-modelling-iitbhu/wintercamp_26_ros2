"""Shared plumbing for the student-facing task2a / task2b scripts."""
from __future__ import annotations

import importlib.util
import json
import os

import numpy as np

from .control import GAIN_SCALE
from .runner import run_scenario


def load_class(path, name="PIDController"):
    spec = importlib.util.spec_from_file_location("student_pid", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return getattr(mod, name)


def make_controller(cls, gains, stage):
    """Apply stage locks: stage 1 = P only, stage 2 = P + D, stage 3 = P + I + D."""
    c = cls()
    c.kp = float(gains["kp"]) * GAIN_SCALE["kp"]
    c.ki = float(gains["ki"]) * GAIN_SCALE["ki"] if stage >= 3 else 0.0
    c.kd = float(gains["kd"]) * GAIN_SCALE["kd"] if stage >= 2 else 0.0
    return c


def save_plot(log, path, title, axis_names=("z",)):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    a = log.arrays()
    t = a["t"]
    fig, ax = plt.subplots(figsize=(10, 4.5))
    for name in axis_names:
        i = "xyz".index(name)
        ax.plot(t, a["true"][:, i], label=f"{name} (actual)")
        ax.plot(t, a["target"][:, i], "--", label=f"{name} (target)")
    ax.set_ylabel("position (m)"); ax.set_xlabel("time (s)"); ax.legend(); ax.set_title(title); ax.grid(alpha=.3)
    for ev in log.events:
        ax.axvline(ev[0], color="r", alpha=.3)
        ax.text(ev[0], ax.get_ylim()[1], " " + ev[1], color="r", va="top", fontsize=8)
    fig.tight_layout(); fig.savefig(path, dpi=110); plt.close(fig)
