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
