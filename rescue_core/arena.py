"""Seeded arena layouts: buildings (obstacles) and survivors."""
from __future__ import annotations

import json
from collections import deque

import numpy as np

from .grid import N, make_cell, neighbours, parse_cell

HOME_CELL = "F7"             # landing pad (next to the centre of the arena)
N_STANDING = 6
N_COLLAPSED = 3
N_CRITICAL = 3
N_STABLE = 4
N_TREES = 0              # trees removed (set > 0 to bring them back)
N_RUBBLE_TYPES = 4          # pancake, tilted slabs, rubble heap, wall remnant

CAMP_SEED = 5521             # the arena students fly in
PRACTICE_SEEDS = (11, 12, 13, 14, 15)
HIDDEN_SEED = 481304          # mentors only (override with env var in mentor scripts)


def _reachable(blocked: set[str], start: str) -> set[str]:
    seen, q = {start}, deque([start])
    while q:
        for n in neighbours(q.popleft()):
            if n not in seen and n not in blocked:
                seen.add(n)
                q.append(n)
    return seen


MIN_SURVIVOR_GAP = 3      # cells (Chebyshev distance) between any two survivors


def _spread_ok(cells: list[str]) -> bool:
    """Survivors must be scattered: well apart, and not all on one side of the arena."""
    rc = [parse_cell(c) for c in cells]
    for i in range(len(rc)):
        for j in range(i + 1, len(rc)):
            if max(abs(rc[i][0] - rc[j][0]), abs(rc[i][1] - rc[j][1])) < MIN_SURVIVOR_GAP:
                return False
    left = sum(c < N // 2 for c, _ in rc)
    top = sum(r < N // 2 for _, r in rc)
    return min(left, len(rc) - left) >= 2 and min(top, len(rc) - top) >= 2


def generate_layout(seed: int) -> dict:
    """Return {'seed', 'home', 'standing', 'collapsed', 'survivors':[{cell,kind}]}.

    Guarantees: buildings never block home, every survivor can be reached from
    home through free cells, and survivors sit on distinct free cells.
    """
    rng = np.random.default_rng(seed)
    all_cells = [make_cell(c, r) for r in range(N) for c in range(N)]
    hc, hr = parse_cell(HOME_CELL)
    keep_free = {HOME_CELL, *neighbours(HOME_CELL)}

    for _ in range(5000):
        pool = [c for c in all_cells if c not in keep_free]
        picks = [str(c) for c in rng.choice(pool, N_STANDING + N_COLLAPSED, replace=False)]
        standing, collapsed = picks[:N_STANDING], picks[N_STANDING:]
        blocked = set(picks)
        free = [c for c in all_cells if c not in blocked and c != HOME_CELL]
        # avoid survivors touching the very edge row/col of the image margin
        survivors_cells = [str(c) for c in rng.choice(free, N_CRITICAL + N_STABLE, replace=False)]
        if not _spread_ok(survivors_cells):
            continue
        reach = _reachable(blocked, HOME_CELL)
        if not all(s in reach for s in survivors_cells):
            continue
        # critical survivors tend to be next to ruins (harder to reach)
        near = [s for s in survivors_cells
                if any(n in blocked for n in neighbours(s))]
        far = [s for s in survivors_cells if s not in near]
        ordered = near + far
        critical, stable = ordered[:N_CRITICAL], ordered[N_CRITICAL:]
        survivors = ([{"cell": c, "kind": "critical"} for c in sorted(critical)] +
                     [{"cell": c, "kind": "stable"} for c in sorted(stable)])
        occupied = blocked | set(survivors_cells) | {HOME_CELL}
        rng_t = np.random.default_rng(int(seed) + 777)            # separate stream: layout above is unchanged
        spots = [c for c in all_cells if c not in occupied]
        tree_cells = [str(c) for c in rng_t.choice(spots, N_TREES, replace=False)]
        trees = [{"cell": c, "dx": round(float(rng_t.uniform(-0.22, 0.22)), 3),
                  "dy": round(float(rng_t.uniform(-0.22, 0.22)), 3),
                  "r": round(float(rng_t.uniform(0.13, 0.21)), 3)} for c in sorted(tree_cells)]
        rng_r = np.random.default_rng(int(seed) + 333)
        variants = {c: int(rng_r.integers(0, N_RUBBLE_TYPES)) for c in sorted(collapsed)}
        # make sure the ruins are not all the same type
        for i, c in enumerate(sorted(collapsed)):
            if len(set(variants.values())) < 3:
                variants[c] = (i + int(seed)) % N_RUBBLE_TYPES
        return {
            "seed": int(seed),
            "home": HOME_CELL,
            "standing": sorted(standing),
            "collapsed": sorted(collapsed),
            "survivors": survivors,
            "trees": trees,                     # decorative (not obstacles)
            "rubble_types": variants,           # cell -> 0..3, same look in 2-D image and 3-D sim
        }
    raise RuntimeError("could not generate a valid layout")


def obstacles(layout: dict) -> set[str]:
    """All no-fly cells (standing buildings + collapsed ruins)."""
    return set(layout["standing"]) | set(layout["collapsed"])


def save_layout(layout: dict, path: str) -> None:
    with open(path, "w") as f:
        json.dump(layout, f, indent=2)


def load_layout(path: str) -> dict:
    with open(path) as f:
        return json.load(f)
