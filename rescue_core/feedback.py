"""Plain-language feedback from run metrics (so tuning is never blind)."""
from __future__ import annotations


def feedback_2a(m: dict, stage: int) -> list[str]:
    out = []
    if m["crashed"]:
        out.append(f"The drone crashed ({m['crash_reason']}). With P alone it overshoots and swings; "
                   "try a smaller P, or add some D to brake it.")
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
        out.append(f"Crashed ({m['crash_reason']}). Check which axis oscillated: lower its P or raise its D.")
    elif not m["took_off"]:
        out.append("The drone never finished its takeoff climb (it must reach 1.8 m). Tune the Z sliders: "
                   "enough Kp to lift, and Ki to close the gap.")
    else:
        if not m["bronze"]:
            out.append(f"Bronze not yet: longest time inside +-0.2 m was {m['longest_in_band_0.2']:.1f} s (need 20 s).")
            for ax in "xyz":
                off = m.get(f"hold_error_{ax}", 0.0)
                if off > 0.08:
                    out.append(f"{ax.upper()} was on average {off*100:.0f} cm off while it should be still. "
                               f"Steady offset: more {ax.upper()} Ki. Swinging: more {ax.upper()} Kd.")
        else:
            out.append("BRONZE: steady hover held. You can start Task 3 (bonus).")
        if m.get("silver"):
            out.append("SILVER: it recovered from the gust.")
        elif "recovered_0.3_within_5s" in m and m["bronze"]:
            out.append("Silver not yet: after the gust it should be back within 0.3 m in 5 s "
                       f"(peak offset {m['gust_max_dev']:.2f} m). A stronger I and D help.")
        if m.get("gold"):
            out.append("GOLD: both gusts barely moved it, and it settled tightly again.")
        elif "final_hold_dev" in m and m.get("silver"):
            out.append(f"Gold not yet: gust push-away {max(m['gust_max_dev'], m['gust2_max_dev']):.2f} m (need <= 0.85), "
                       f"hover 5 s after the 2nd gust within {m['final_hold_dev']:.2f} m (need <= 0.15).")
    return out
