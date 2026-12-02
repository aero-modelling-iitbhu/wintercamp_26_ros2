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
    (_, z1), (ts2, z2), (ts3, _) = scenario.STEPS
    tp = scenario.PAYLOAD_T
    seg2 = (t >= ts2) & (t < ts3)
    m = {}
    m["crashed"] = log.crashed
    m["crash_reason"] = log.crash_reason
    m["complete"] = bool(t[-1] >= scenario.duration - 0.1)
    m["reach_time_1"] = _settle_time(t, z, z1, 0.0, ts2, band=0.15)
    m["overshoot_pct"] = float(max(0.0, (z[seg2].max() - z2) / (z2 - z1) * 100.0)) if seg2.any() else 100.0
    m["settle_time_step"] = _settle_time(t, z, z2, ts2, ts3)
    last6 = (t >= ts3 - 6.0) & (t < ts3)
    m["steady_error"] = float(np.abs(z[last6] - z2).mean()) if last6.any() else 9.9
    after = (t >= tp)
    m["payload_sag"] = float(max(0.0, (z1 - z[after]).max())) if after.any() else 9.9
    m["payload_recovery"] = _settle_time(t, z, z1, tp, scenario.duration)
    return m


# ---------------------------------------------------------------- Task 2b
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
    err = np.linalg.norm(a["true"] - a["target"], axis=1)         # 3-D position error
    hold = (t >= t0) & (t < t0 + scenario.HOLD_END)
    m["longest_in_band_0.2"] = _longest_run(err[hold] <= 0.2, 0.02)
    m["bronze"] = m["longest_in_band_0.2"] >= 20.0 and bool(t[-1] >= scenario.duration - 0.1)
    if scenario.stage < 3:
        m["silver"] = m["gold"] = False
        return m
    g_end = t0 + scenario.GUST_T + scenario.GUST_LEN
    rec = (t >= g_end) & (t <= g_end + 5.0)
    m["gust_max_dev"] = float(err[(t >= t0 + scenario.GUST_T) & (t <= g_end + 5.0)].max()) if rec.any() else 9.9
    m["recovered_0.3_within_5s"] = bool(rec.any() and (err[rec] <= 0.3).any())
    m["silver"] = m["bronze"] and m["recovered_0.3_within_5s"] and bool(t[-1] >= scenario.duration - 0.1)
    # square path: distance from the nominal polyline
    sq0 = t0 + scenario.SQUARE_T0
    sq1 = sq0 + scenario.LEG_S * (len(scenario.SQUARE) - 1)
    sel = (t >= sq0) & (t <= sq1)
    pts = np.array(scenario.SQUARE)
    dev = []
    for xy in a["true"][sel][:, :2]:
        d = 1e9
        for p0, p1 in zip(pts[:-1], pts[1:]):
            v = p1 - p0
            f = np.clip(np.dot(xy - p0, v) / np.dot(v, v), 0, 1)
            d = min(d, float(np.linalg.norm(xy - (p0 + f * v))))
        dev.append(d)
    m["square_max_dev"] = float(max(dev)) if dev else 9.9
    m["gold"] = m["silver"] and m["square_max_dev"] <= 0.25 and bool(t[-1] >= sq1)
    return m
