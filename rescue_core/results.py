"""Result files: written when a task run completes, one per student per task.

    results/result_<task>_<name>.json

Contains the student's name, the measured metrics (no points - mentors grade by hand) and the
gains / file hashes needed to re-run the same flight.  A checksum catches casual edits.  It is NOT a security feature
(students can read this code), so mentors verify with `mentor/verify_result.py`, which
re-runs the submitted controller + gains: flights are deterministic, so genuine metrics
reproduce exactly.  The screen-recording video is the second check.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import time

from . import __version__

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
NAME_FILE = os.path.join(ROOT, "student.json")
RESULTS_DIR = os.path.join(ROOT, "results")
_SALT = "rescue-camp-v1"


def _safe(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]+", "_", name.strip()).strip("_") or "unknown"


def set_student_name(name: str) -> str:
    with open(NAME_FILE, "w") as f:
        json.dump({"name": name.strip()}, f)
    return name.strip()


def student_name(ask: bool = True) -> str:
    """Name from $RESCUE_STUDENT, then student.json; asks once on a terminal."""
    n = os.environ.get("RESCUE_STUDENT", "").strip()
    if n:
        return n
    try:
        with open(NAME_FILE) as f:
            n = json.load(f).get("name", "").strip()
        if n:
            return n
    except (OSError, ValueError):
        pass
    if ask and sys.stdin is not None and sys.stdin.isatty():
        n = input("Your full name (it goes in your result file): ").strip()
        if n:
            return set_student_name(n)
    return "unknown"


def file_sha256(path: str) -> str:
    try:
        with open(path, "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()
    except OSError:
        return ""


def _checksum(body: dict) -> str:
    return hashlib.sha256((_SALT + json.dumps(body, sort_keys=True, default=str)).encode()).hexdigest()


def _best(history: list) -> int | None:
    """The run number of the best attempt: the entry with the highest `rank` (a list of numbers, compared in order)."""
    ranked = [h for h in history if "rank" in h]
    if not ranked:
        return None
    return max(ranked, key=lambda h: tuple(h["rank"]))["run"]


def write_result(task: str, data: dict, name: str | None = None, files: dict | None = None,
                 out_dir: str | None = None, history_entry: dict | None = None) -> str:
    """Write results/result_<task>_<name>.json and return its path.

    With `history_entry`, the file also keeps EVERY earlier run: the entries already in the old file are
    carried over and the new one is added (numbered).  If the old file was edited, that is noted.
    """
    name = name or student_name()
    out_dir = out_dir or RESULTS_DIR
    path = os.path.join(out_dir, f"result_{task}_{_safe(name)}.json")
    body = {
        "student": name,
        "task": task,
        "finished_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "software_version": __version__,
        "files_sha256": {k: file_sha256(v) for k, v in (files or {}).items()},
        **data,
    }
    if history_entry is not None:
        history, edited = [], False
        try:
            with open(path) as f:
                old = json.load(f)
            history = list(old.get("history", []))
            edited = bool(old.get("earlier_file_edited")) or not checksum_ok(old)
        except (OSError, ValueError, AttributeError):
            pass                                              # no earlier file: this is the first run
        history.append({"run": len(history) + 1, "at": body["finished_at"], **history_entry})
        body["history"] = history
        body["runs"] = len(history)
        body["best_run"] = _best(history)
        body["earlier_file_edited"] = edited
    body["checksum"] = _checksum({k: v for k, v in body.items() if k != "checksum"})
    os.makedirs(out_dir, exist_ok=True)
    with open(path, "w") as f:
        json.dump(body, f, indent=2, default=str)
    return path


def checksum_ok(body: dict) -> bool:
    given = body.get("checksum")
    rest = {k: v for k, v in body.items() if k != "checksum"}
    return given == _checksum(rest)
