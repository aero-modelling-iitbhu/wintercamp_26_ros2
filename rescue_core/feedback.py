"""Plain-language feedback from run metrics (so tuning is never blind)."""
from __future__ import annotations

import numpy as np

from .scoring import BRONZE_BAND, BRONZE_TIME, GOLD_PEAK, GOLD_TAIL, SILVER_BAND, SILVER_TIME

LATE = ("Remember: the TEST drone reacts later than the practice drone. If it wobbles here but not in "
        "practice, your gains are too aggressive.")


def feedback_2a(m: dict, stage: int) -> list[str]:
    out = []
    if m["crashed"]:
        out.append(f"The drone crashed ({m['crash_reason']}). With P alone it overshoots and swings; "
                   "try a smaller P, or add some D to brake it. " + LATE)
    if m["reach_time_1"] == float("inf"):
        out.append("It never settled at the first height. Is P too small (too lazy), or too big (it keeps swinging)?")
    elif m["reach_time_1"] > 8:
        out.append(f"It took {m['reach_time_1']:.1f} s to reach the first height. A bigger P pushes harder.")
    if m["overshoot_pct"] > 20:
        out.append(f"Overshoot {m['overshoot_pct']:.0f}% on takeoff. Too much P or too little D - D is the brake. "
                   "Also check that your integral isn't winding up (clamp it!).")
    if m["settle_time_step"] == float("inf") or m["settle_time_step"] > 10:
        out.append("It is slow to settle after takeoff (oscillating or creeping).")
    if m["crashed"]:
        return out[:1]
    if stage >= 3 and m["steady_error"] > 0.05:
        out.append(f"It sits {m['steady_error']*100:.0f} cm off target when it should be still. "
                   "That's the job of I (weak motors and a sagging battery pull it down).")
    if stage < 3 and m["steady_error"] > 0.1:
        out.append("It sits off target. That is the steady-state error: stage 3 unlocks I to fix it.")
    if m["payload_recovery"] == float("inf") or m["payload_recovery"] > 10:
        out.append(f"After the package drop it dropped {m['payload_sag']:.2f} m and did not recover quickly. "
                   "I remembers the extra weight - is it big enough?")
    if not out:
        out.append("Nice. Steady, quick and no big overshoot. Can you make the step even faster without overshooting?")
    return out


def feedback_2b(m: dict) -> list[str]:
    out = []
    if m["crashed"]:
        out.append(f"Crashed ({m['crash_reason']}). Check which axis oscillated: lower its P or raise its D. " + LATE)
    elif not m["took_off"]:
        out.append("The drone never finished its takeoff climb (it must reach 1.8 m). Tune the Z sliders: "
                   "enough Kp to lift, and Ki to close the gap.")
    else:
        if not m["bronze"]:
            out.append(f"Bronze not yet: all three axes must be inside their own limits together for {BRONZE_TIME:.0f} s "
                       f"(your best: {m['longest_in_band']:.1f} s).")
            for ax in "xyz":
                best = m.get(f"longest_in_band_{ax}", 0.0)
                if best < BRONZE_TIME:
                    out.append(f"{ax.upper()} stayed within {BRONZE_BAND[ax]} m for only {best:.1f} s "
                               f"(average {m.get(f'hold_error_{ax}', 0.0)*100:.0f} cm off later on). "
                               f"Steady offset: more {ax.upper()} Ki. Swinging: more {ax.upper()} Kd.")
        else:
            out.append("BRONZE: steady hover held.")
        if m.get("silver"):
            out.append("SILVER: it recovered from the gust.")
        elif "recovered_after_gust" in m and m["bronze"]:
            limits = ", ".join(f"{ax.upper()} {SILVER_BAND[ax]} m" for ax in "xyz")
            out.append(f"Silver not yet: within {SILVER_TIME:.0f} s after the first gust it should be back inside "
                       f"{limits}. Which gains resist a push?")
        if m.get("gold"):
            out.append("GOLD: the gusts barely moved it on any axis, and it settled tightly again.")
        elif "final_hold_dev" in m and m.get("silver"):
            for ax in "xyz":
                peak, rest = m[f"gust_peak_{ax}"], m[f"final_hold_{ax}"]
                if peak > GOLD_PEAK[ax] or rest > GOLD_TAIL[ax]:
                    out.append(f"Gold not yet on {ax.upper()}: pushed {peak:.2f} m (need <= {GOLD_PEAK[ax]}), "
                               f"settled within {rest:.2f} m (need <= {GOLD_TAIL[ax]}).")
    return out


def practice_hint(axis: str, error) -> str:
    """A hint from how one axis behaved over the last few seconds of practice.  error = target - position.
    It describes what the drone is doing and asks a question; it does not give the answer."""
    e = np.asarray(error, dtype=float)
    mean, span = float(e.mean()), float(np.ptp(e))
    crossings = int(np.sum(np.diff(np.sign(e - mean)) != 0))
    name = axis.upper()
    if span > 0.12 and crossings >= 3:
        half = len(e) // 2
        if np.ptp(e[half:]) > 1.1 * np.ptp(e[:half]):
            return f"{name}: the swings are GROWING. Something is pushing too hard, or reacting too late."
        return f"{name}: it keeps swinging ({span*100:.0f} cm from side to side). Which term acts as the brake?"
    if abs(mean) > 0.05 and span < 0.05:
        return f"{name}: it is calm but stays {abs(mean)*100:.0f} cm off target. Which term remembers an error?"
    if abs(mean) > 0.4:
        return f"{name}: still far from the target ({abs(mean)*100:.0f} cm). Is the push strong enough?"
    if span > 0.05:
        return f"{name}: it is still creeping, about {abs(mean)*100:.0f} cm off. Too much brake, or too little push?"
    if abs(mean) > 0.02:
        return f"{name}: nearly there, {abs(mean)*100:.0f} cm off. Can you close the last gap without new wobble?"
    return f"{name}: steady and on target here. Now ask: how quickly did it get there, and will it survive the TEST?"


# ---------------------------------------------------------------- Task 3 / 3b
def feedback_mission(m: dict, level: int, survivors: list, path: list, picture: str = "task3_path.png") -> list[str]:
    """What went wrong in a Task 3 / 3b flight, and what to try.  Hints only: never the answer.

    m = mission_metrics(...);  survivors = [{"cell", "kind"}, ...];  path = [(t, x, y, z, battery%), ...]
    """
    from .grid import cell_to_xy

    out: list[str] = []
    ended = m.get("ended_early") or ""
    if "crashed" in ended:
        out.append(f"The flight ended: {ended}. Look at {picture}: where does the line stop? Two usual causes: "
                   "(1) the route goes through a building or ruin cell; (2) the drone is too fast for your Task 2b "
                   "gains, so it swings wide at a corner. Try a lower speed, or improve your 2b gains.")
    elif "battery" in ended:
        out.append(f"The battery ran out ({ended}) after {m['rescued_count']} rescues. Battery is used every second, "
                   "and more when flying fast. Where does the path wander or stop for longer than it needs to?")
    elif "time limit" in ended:
        out.append("The time limit (300 s) passed. Is the drone waiting for something? Check what your program "
                   "does after each rescue, and whether it ever moves on.")

    rescued = {r["cell"] for r in m.get("rescue_log", [])}
    missed = [s for s in survivors if s["cell"] not in rescued]
    if missed and level >= 2:
        near, never = [], []
        for s in missed:
            sx, sy = cell_to_xy(s["cell"])
            close = any(((x - sx) ** 2 + (y - sy) ** 2) ** 0.5 <= 0.45 and z > 0.5 for _, x, y, z, _b in path)
            (near if close else never).append(f"{s['cell']} ({s['kind']})")
        if near:
            out.append("The drone came within 0.45 m of " + ", ".join(near) + " but did not rescue them. A rescue needs "
                       "2 seconds of CALM hovering (slower than 0.35 m/s). Was the drone still wobbling when you moved "
                       "on? Hover longer, approach more slowly, or improve your 2b gains.")
        if never and "crashed" not in ended and "battery" not in ended:
            out.append("The drone never got close to " + ", ".join(never) + ". Is every survivor in your list? "
                       "Is the loop going through all of them?")
        elif never:
            out.append("Not reached before the flight ended: " + ", ".join(never) + ".")
    for v in m.get("order_violations", [])[:1]:
        out.append(f"Order: {v}. ALL critical (red) survivors must be rescued before any stable (yellow) one.")
    if m.get("nofly_cells_entered"):
        out.append("No-fly cells entered: " + ", ".join(m["nofly_cells_entered"]) + ". Every building or ruin cell is "
                   "forbidden at any height, and the drone drifts at corners, so a route that grazes a building is risky. "
                   f"Check {picture} for the red X.")
    if not ended and m["all_rescued"] and not m["landed_home"]:
        out.append("Everyone is rescued, but the drone did not land on the home pad. Fly back to the home cell first, "
                   "and only then land.")
    if not ended and m["rescued_count"] == 0:
        out.append("Nobody was rescued. Did the drone fly to a survivor and HOVER there, or did it only pass by?")

    if not out:
        if level == 1:
            out.append("Level 1 done. Next: rescue ALL survivors with a loop, then fly home and land. "
                       "You will need a route around the buildings (plan_route).")
        elif level == 5 and m["battery_left_pct"] > 0:
            out.append(f"All levels met, with {m['battery_left_pct']:.0f}% battery left. Can you do it with even less?")
        elif level < 5:
            out.append("Levels 1 to 4 are done. Now try level 5: the battery is limited, so make the flight cheaper.")
    return out


# ---------------------------------------------------------------- Task 2 history
def run_summary_task2(task: str, m: dict, gains: dict, hints: list, tuning: dict | None = None) -> dict:
    """One line of the Task 2a / 2b run history: the gains tried, what happened, what the hints said."""
    entry = {"gains": gains, "crashed": bool(m.get("crashed")), "hints": hints, "metrics": m}
    if tuning is not None:
        entry["tuning"] = tuning                 # time spent tuning up to this test run
    if task == "2b":
        medals = [k for k in ("bronze", "silver", "gold") if m.get(k)]
        entry.update(medals=medals, levels_met_count=len(medals),
                     rank=[len(medals), int(bool(m.get("took_off"))), -float(m.get("final_hold_dev", 9.0))])
    else:
        entry["rank"] = [int(not m.get("crashed")), -min(float(m.get("settle_time_step", 99.0)), 99.0),
                         -float(m.get("steady_error", 9.0))]
    return entry
