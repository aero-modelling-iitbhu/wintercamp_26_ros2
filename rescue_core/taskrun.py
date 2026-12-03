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
    fig, axs = plt.subplots(3, 1, figsize=(10, 8), sharex=True)
    for name in axis_names:
        i = "xyz".index(name)
        axs[0].plot(t, a["true"][:, i], label=f"{name} (actual)")
        axs[0].plot(t, a["target"][:, i], "--", label=f"{name} (target)")
    axs[0].set_ylabel("position (m)"); axs[0].legend(); axs[0].set_title(title); axs[0].grid(alpha=.3)
    terms = np.array(log.terms) if len(log.terms) else np.zeros((len(t), 3))
    for k, lab in enumerate(("P", "I", "D")):
        axs[1].plot(t, terms[:, k], label=lab)
    axs[1].plot(t, terms.sum(axis=1), "k", lw=1, label="P+I+D")
    axs[1].set_ylabel("contribution (rc units)"); axs[1].legend(ncol=4); axs[1].grid(alpha=.3)
    axs[2].plot(t, a["rc"][:, 2], label="throttle")
    axs[2].plot(t, a["rc"][:, 1], label="pitch (x)")
    axs[2].plot(t, a["rc"][:, 0], label="roll (y)")
    axs[2].set_ylabel("command (1000..2000)"); axs[2].set_xlabel("time (s)"); axs[2].legend(ncol=3); axs[2].grid(alpha=.3)
    for ev in log.events:
        for ax in axs:
            ax.axvline(ev[0], color="r", alpha=.3)
        axs[0].text(ev[0], axs[0].get_ylim()[1], " " + ev[1], color="r", va="top", fontsize=8)
    fig.tight_layout(); fig.savefig(path, dpi=110); plt.close(fig)
