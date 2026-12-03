"""How long a student has spent tuning (Task 2).  Mentors use it when they grade.

The clock starts at the first Practice (or TEST) press and counts only while the simulator is running.
It is kept in results/.tuning_<task>.json, so restarting the programs does not reset it.
"""
from __future__ import annotations

import json
import os
import time

from .results import RESULTS_DIR

SAVE_EVERY_S = 5.0


class TuningClock:
    def __init__(self, task: str, folder: str = RESULTS_DIR):
        self.path = os.path.join(folder, f".tuning_{task}.json")
        self.data = {"first_started": "", "active_s": 0.0, "practice_runs": 0, "test_runs": 0}
        try:
            with open(self.path) as f:
                self.data.update(json.load(f))
        except (OSError, ValueError):
            pass
        self._last = None
        self._saved = time.monotonic()

    def run_started(self, mode: str):
        self.tick()
        if not self.data["first_started"]:
            self.data["first_started"] = time.strftime("%Y-%m-%d %H:%M:%S")
        self.data["practice_runs" if mode == "practice" else "test_runs"] += 1
        if self._last is None:
            self._last = time.monotonic()
        self.save()

    def tick(self):
        if self._last is None:                      # nothing has been started yet in this session
            return
        now = time.monotonic()
        self.data["active_s"] += now - self._last
        self._last = now
        if now - self._saved > SAVE_EVERY_S:
            self.save()

    def snapshot(self) -> dict:
        self.tick()
        return dict(self.data, active_s=round(self.data["active_s"], 1))

    def save(self):
        self._saved = time.monotonic()
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        with open(self.path, "w") as f:
            json.dump(self.data, f)
