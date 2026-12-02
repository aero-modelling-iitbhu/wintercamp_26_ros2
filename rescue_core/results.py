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


def write_result(task: str, data: dict, name: str | None = None, files: dict | None = None,
                 out_dir: str | None = None) -> str:
    """Write results/result_<task>_<name>.json and return its path."""
    name = name or student_name()
    body = {
        "student": name,
        "task": task,
        "finished_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "software_version": __version__,
        "files_sha256": {k: file_sha256(v) for k, v in (files or {}).items()},
        **data,
    }
    body["checksum"] = _checksum({k: v for k, v in body.items() if k != "checksum"})
    out_dir = out_dir or RESULTS_DIR
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, f"result_{task}_{_safe(name)}.json")
    with open(path, "w") as f:
        json.dump(body, f, indent=2, default=str)
    return path


def checksum_ok(body: dict) -> bool:
    given = body.get("checksum")
    rest = {k: v for k, v in body.items() if k != "checksum"}
    return given == _checksum(rest)
