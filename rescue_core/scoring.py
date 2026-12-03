"""Measurements shared by the student checkers and the mentor scripts.

There is NO automatic scoring: mentors grade by hand.  These functions only measure what happened.
"""
from __future__ import annotations

def compare_task1(truth: list[dict], answer: list[dict]) -> dict:
    """Compare a Task 1 answer with the truth.  No points: just what was found.

    A survivor is 'found' if the answer has an entry in the same cell.
    """
    ans = {}
    for a in answer:
        ans.setdefault(a["cell"], a["kind"])
    correct = missed = wrong = missed_critical = 0
    msgs = []
    truth_cells = set()
    for t in truth:
        truth_cells.add(t["cell"])
        if t["cell"] not in ans:
            missed += 1
            missed_critical += t["kind"] == "critical"
            msgs.append(f"missed a {t['kind']} survivor in {t['cell']}")
        elif ans[t["cell"]] != t["kind"]:
            wrong += 1
            msgs.append(f"{t['cell']} has a survivor but you called it {ans[t['cell']]}")
        else:
            correct += 1
    false_alarms = [c for c in ans if c not in truth_cells]
    msgs += [f"false alarm in {c}" for c in false_alarms]
    return {"correct": correct, "total": len(truth), "missed": missed, "missed_critical": missed_critical,
            "wrong_kind": wrong, "false_alarms": len(false_alarms), "messages": msgs}



# ---------------------------------------------------------------- Task 2a
def _settle_time(t, z, target, t0, t1, band=0.10):
    """Seconds after t0 until z stays within +-band of target until t1 (inf if never)."""
    import numpy as np
    seg = (t >= t0) & (t < t1)
    ts, zs = t[seg], z[seg]
    outside = np.where(np.abs(zs - target) > band)[0]
    if len(outside) == 0:
        return 0.0
    last = outside[-1]
    if last >= len(ts) - 1:
        return float("inf")
    return float(ts[last + 1] - t0)


def metrics_task2a(log, scenario) -> dict:
    import numpy as np
    a = log.arrays()
    t, z = a["t"], a["true"][:, 2]
    goal, tp = scenario.TARGET_Z, scenario.PAYLOAD_T
    before = t < tp
    m = {}
    m["crashed"] = log.crashed
    m["crash_reason"] = log.crash_reason
    m["complete"] = bool(t[-1] >= scenario.duration - 0.1)
    m["reach_time_1"] = _settle_time(t, z, goal, 0.0, tp, band=0.15)
    m["overshoot_pct"] = float(max(0.0, (z[before].max() - goal) / (goal - z[0]) * 100.0))
    m["settle_time_step"] = _settle_time(t, z, goal, 0.0, tp)          # takeoff -> stays within 10 cm
    last6 = (t >= tp - 6.0) & before
    m["steady_error"] = float(np.abs(z[last6] - goal).mean()) if last6.any() else 9.9
    after = (t >= tp)
    m["payload_sag"] = float(max(0.0, (goal - z[after]).max())) if after.any() else 9.9
    m["payload_recovery"] = _settle_time(t, z, goal, tp, scenario.duration)
    return m


# ---------------------------------------------------------------- Task 2b
# Every axis has its own limits (metres).  A level is reached only when ALL three axes meet theirs.
BRONZE_BAND = {"x": 0.25, "y": 0.30, "z": 0.15}   # how close the hover must stay ...
BRONZE_TIME = 10.0                                # ... for this many seconds without a break
SILVER_BAND = {"x": 0.30, "y": 0.35, "z": 0.20}   # back this close ...
SILVER_TIME = 6.0                                 # ... within this many seconds after the first gust ends
GOLD_PEAK = {"x": 0.90, "y": 0.80, "z": 0.40}     # largest push-away allowed in either gust
GOLD_TAIL = {"x": 0.22, "y": 0.27, "z": 0.12}     # how tight the hover must be 5 s after the second gust


def _longest_run(mask, dt):
    best = cur = 0
    for v in mask:
        cur = cur + 1 if v else 0
        best = max(best, cur)
    return best * dt


def metrics_task2b(log, scenario) -> dict:
    import numpy as np
    a = log.arrays()
    t = a["t"]
    m = {"crashed": log.crashed, "crash_reason": log.crash_reason, "took_off": log.t_takeoff is not None,
         "bronze": False, "silver": False, "gold": False}
    if log.t_takeoff is None or log.crashed:
        return m
    t0 = log.t_takeoff
    off = np.abs(a["true"] - a["target"])                         # per axis: columns x, y, z
    err = np.linalg.norm(a["true"] - a["target"], axis=1)         # 3-D position error
    full = bool(t[-1] >= scenario.duration - 0.1)
    def inside(bands):                                            # all three axes within their own limit
        return np.all(off <= np.array([bands[ax] for ax in "xyz"]), axis=1)
    hold = (t >= t0) & (t < t0 + scenario.HOLD_END)
    m["longest_in_band"] = _longest_run(inside(BRONZE_BAND)[hold], 0.02)
    for i, ax in enumerate("xyz"):
        m[f"longest_in_band_{ax}"] = _longest_run(off[hold, i] <= BRONZE_BAND[ax], 0.02)
    m["bronze"] = m["longest_in_band"] >= BRONZE_TIME and full
    late = (t >= t0 + 20.0) & (t < t0 + scenario.HOLD_END)       # per axis, once it should be still
    if late.any():
        mean = off[late].mean(axis=0)
        m["hold_error_x"], m["hold_error_y"], m["hold_error_z"] = (float(v) for v in mean)
    if scenario.stage < 3:
        m["silver"] = m["gold"] = False
        return m
    def gust(start):
        g0, g_end = t0 + start, t0 + start + scenario.GUST_LEN
        during = (t >= g0) & (t <= g_end + 5.0)
        after = (t >= g_end) & (t <= g_end + SILVER_TIME)
        peaks = off[during].max(axis=0) if after.any() else np.full(3, 9.9)
        return (float(err[during].max()) if after.any() else 9.9), peaks, after
    m["gust_max_dev"], peaks1, after1 = gust(scenario.GUST_T)
    m["recovered_after_gust"] = bool(after1.any() and inside(SILVER_BAND)[after1].any())
    m["silver"] = m["bronze"] and m["recovered_after_gust"] and full
    # gold: both gusts kept small on every axis, and back to a tight hover within 5 s of the second one
    m["gust2_max_dev"], peaks2, _ = gust(scenario.GUST2_T)
    tail = t >= t0 + scenario.GUST2_T + scenario.GUST_LEN + 5.0
    m["final_hold_dev"] = float(err[tail].max()) if tail.any() else 9.9
    ok = True
    for i, ax in enumerate("xyz"):
        m[f"gust_peak_{ax}"] = float(max(peaks1[i], peaks2[i]))
        m[f"final_hold_{ax}"] = float(off[tail, i].max()) if tail.any() else 9.9
        ok = ok and m[f"gust_peak_{ax}"] <= GOLD_PEAK[ax] and m[f"final_hold_{ax}"] <= GOLD_TAIL[ax]
    m["gold"] = m["silver"] and ok
    return m
