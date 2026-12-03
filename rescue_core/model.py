"""Builds the MuJoCo scene (stylised town + drone) from an arena layout."""
from __future__ import annotations

import io
import json

import numpy as np

from .grid import ARENA_M, CELL_M, IMG_PX, MARGIN_PX, cell_to_xy
from .render import render_terrain

DRONE_MASS = 0.8                     # kg
HOME_Z = 0.065                       # drone body height when sitting on the pad (m)
GROUND_HALF = ARENA_M / 2 * IMG_PX / (IMG_PX - 2 * MARGIN_PX)   # image covers margins too


def _building_xml(layout, rng):
    parts = []
    for i, cell in enumerate(layout["standing"]):
        x, y = cell_to_xy(cell)
        h = float(rng.uniform(1.9, 2.6))
        parts.append(f'<geom name="bld_s{i}" type="box" pos="{x:.3f} {y:.3f} {h/2:.3f}" '
                     f'size="0.40 0.40 {h/2:.3f}" rgba="0.50 0.53 0.58 1"/>')
        parts.append(f'<geom name="bld_s{i}_roof" type="box" pos="{x:.3f} {y:.3f} {h + 0.02:.3f}" '
                     f'size="0.33 0.33 0.02" rgba="0.62 0.65 0.71 1" contype="0" conaffinity="0"/>')
    for i, cell in enumerate(layout["collapsed"]):
        x, y = cell_to_xy(cell)
        kind = layout.get("rubble_types", {}).get(cell, 1)
        parts.append(f'<geom name="bld_c{i}_base" type="box" pos="{x:.3f} {y:.3f} 0.06" '
                     f'size="0.40 0.40 0.06" rgba="0.28 0.26 0.24 1"/>')
        g = 0
        def add(kind_, pos, size, extra="", shade=None):
            nonlocal g
            sh = float(rng.uniform(0.38, 0.55)) if shade is None else shade
            parts.append(f'<geom name="bld_c{i}_{g}" type="{kind_}" pos="{pos[0]:.3f} {pos[1]:.3f} {pos[2]:.3f}" '
                         f'{extra} size="{size}" rgba="{sh:.2f} {sh-0.03:.2f} {sh-0.06:.2f} 1"/>')
            g += 1
        if kind == 0:                                  # pancake: flat floors stacked
            for j in range(3):
                yaw = float(rng.uniform(-10, 10))
                add("box", (x + rng.uniform(-0.03, 0.03), y + rng.uniform(-0.03, 0.03), 0.17 + 0.07 * j),
                    f"{0.36 - 0.03 * j:.3f} {0.33 - 0.03 * j:.3f} 0.035", f'euler="0 0 {yaw:.1f}"', 0.42 + 0.05 * j)
        elif kind == 1:                                # tilted slabs
            for j in range(5):
                dx, dy = rng.uniform(-0.28, 0.28, 2)
                sz = rng.uniform(0.04, 0.08)
                add("box", (x + dx, y + dy, 0.12 + sz + 0.02 * j),
                    f"{rng.uniform(0.12, 0.22):.3f} {rng.uniform(0.08, 0.14):.3f} {sz:.3f}",
                    f'euler="{rng.uniform(-25, 25):.1f} 0 {rng.uniform(0, 180):.1f}"')
        elif kind == 2:                                # heap of chunks
            for j in range(9):
                r = float(rng.uniform(0.07, 0.15))
                ang = rng.uniform(0, 6.28); d = abs(rng.normal(0, 0.14))
                add("sphere", (x + d * np.cos(ang), y + d * np.sin(ang), 0.1 + r * 0.8), f"{r:.3f}")
        else:                                          # wall remnant
            side = 1 if rng.random() < 0.5 else -1
            add("box", (x, y + side * 0.30, 0.40), "0.36 0.04 0.28", shade=0.58)
            for j in range(4):
                dx, dy = rng.uniform(-0.25, 0.25), rng.uniform(-0.28, 0.12) * side
                add("box", (x + dx, y + dy, 0.15 + 0.03 * j), f"{rng.uniform(0.10, 0.18):.3f} {rng.uniform(0.07, 0.12):.3f} 0.05",
                    f'euler="{rng.uniform(-20, 20):.1f} 0 {rng.uniform(0, 180):.1f}"')
    return "\n".join(parts)


def _tree_xml(layout):
    parts = []
    for i, t in enumerate(layout.get("trees", [])):
        x, y = cell_to_xy(t["cell"])
        x, y, r = x + t["dx"] * CELL_M, y + t["dy"] * CELL_M, t["r"] * CELL_M
        parts.append(f'<geom name="tree{i}_trunk" type="cylinder" pos="{x:.3f} {y:.3f} 0.14" size="0.035 0.14" '
                     f'rgba="0.36 0.25 0.16 1" contype="0" conaffinity="0"/>')
        parts.append(f'<geom name="tree{i}_crown" type="sphere" pos="{x:.3f} {y:.3f} {0.28 + r:.3f}" size="{r:.3f}" '
                     f'rgba="0.15 0.37 0.18 1" contype="0" conaffinity="0"/>')
        parts.append(f'<geom name="tree{i}_lump" type="sphere" pos="{x - 0.3*r:.3f} {y - 0.2*r:.3f} {0.28 + 1.35*r:.3f}" '
                     f'size="{0.62*r:.3f}" rgba="0.21 0.47 0.23 1" contype="0" conaffinity="0"/>')
    return "\n".join(parts)


def _survivor_xml(layout):
    parts = []
    for i, s in enumerate(layout["survivors"]):
        x, y = cell_to_xy(s["cell"])
        rgba = "0.92 0.14 0.14 1" if s["kind"] == "critical" else "1.0 0.84 0.0 1"
        parts.append(f'<geom name="surv{i}_ring" type="cylinder" pos="{x:.3f} {y:.3f} 0.01" size="0.32 0.01" '
                     f'rgba="{rgba}" contype="0" conaffinity="0"/>')
        parts.append(f'<geom name="surv{i}_body" type="capsule" pos="{x:.3f} {y:.3f} 0.17" size="0.07 0.09" '
                     f'rgba="{rgba}" contype="0" conaffinity="0"/>')
        parts.append(f'<geom name="surv{i}_head" type="sphere" pos="{x:.3f} {y:.3f} 0.34" size="0.06" '
                     f'rgba="0.35 0.26 0.2 1" contype="0" conaffinity="0"/>')
    return "\n".join(parts)


ARM = 0.16                        # motor positions are (+-ARM, +-ARM)
ROTORS = ((1, 1), (-1, 1), (-1, -1), (1, -1))        # front-left, back-left, back-right, front-right
PACKAGE_POS = (0.0, 0.0, 0.092)   # where the package sits on the drone
HIDDEN_Z = -50.0                  # geoms parked far below the ground are invisible


def _drone_xml() -> str:
    """A small quadcopter.  Only `d_body` and the feet collide; everything else is for looks.
    The rotor blades and the package are animated by rescue_core.visuals.DroneVisuals."""
    ghost = 'contype="0" conaffinity="0"'
    carbon, shell, metal = "0.10 0.11 0.13 1", "0.18 0.20 0.26 1", "0.62 0.64 0.68 1"
    g = [f'<geom name="d_body" type="box" size="0.07 0.07 0.025" rgba="{carbon}"/>',
         f'<geom name="d_shell" type="ellipsoid" pos="0 0 0.024" size="0.075 0.058 0.026" rgba="{shell}" {ghost}/>',
         f'<geom name="d_battery" type="box" pos="-0.012 0 -0.034" size="0.045 0.026 0.011" rgba="0.12 0.35 0.70 1" {ghost}/>',
         f'<geom name="d_nose" type="box" pos="0.074 0 0.012" size="0.014 0.026 0.012" rgba="0.95 0.45 0.10 1" {ghost}/>',
         f'<geom name="d_camera" type="sphere" pos="0.078 0 -0.024" size="0.017" rgba="0.05 0.05 0.06 1" {ghost}/>',
         f'<geom name="d_lens" type="sphere" pos="0.093 0 -0.024" size="0.006" rgba="0.30 0.75 0.95 1" {ghost}/>',
         f'<geom name="d_antenna" type="capsule" fromto="-0.06 0 0.035 -0.085 0 0.085" size="0.0025" rgba="{carbon}" {ghost}/>']
    for i, (sx, sy) in enumerate(ROTORS, start=1):
        x, y = sx * ARM, sy * ARM
        colour = "0.97 0.46 0.08" if sx > 0 else "0.25 0.62 0.98"         # front orange, back blue
        led = "0.15 1.0 0.30 1" if sx > 0 else "1.0 0.12 0.10 1"
        g += [f'<geom name="d_arm{i}" type="capsule" fromto="{0.04 * sx} {0.04 * sy} 0 {x} {y} 0" size="0.011" rgba="{carbon}" {ghost}/>',
              f'<geom name="d_motor{i}" type="cylinder" pos="{x} {y} 0.014" size="0.022 0.018" rgba="{shell}" {ghost}/>',
              f'<geom name="d_cap{i}" type="cylinder" pos="{x} {y} 0.035" size="0.008 0.006" rgba="{metal}" {ghost}/>',
              f'<geom name="d_led{i}" type="sphere" pos="{x} {y} -0.012" size="0.009" rgba="{led}" {ghost}/>',
              # two-blade propeller (one flat ellipsoid through the hub) and a faint disc that shows its sweep
              f'<geom name="d_blade{i}" type="ellipsoid" pos="{x} {y} 0.040" size="0.095 0.014 0.0025" rgba="{colour} 1" {ghost}/>',
              f'<geom name="d_disc{i}" type="cylinder" pos="{x} {y} 0.0385" size="0.096 0.0008" rgba="{colour} 0.16" {ghost}/>']
    for i, (sx, sy) in enumerate(ROTORS, start=1):
        g += [f'<geom name="d_leg{i}" type="capsule" fromto="{0.05 * sx} {0.05 * sy} -0.01 {0.12 * sx} {0.12 * sy} -0.045" size="0.005" rgba="{metal}" {ghost}/>',
              f'<geom name="d_foot{i}" type="sphere" pos="{0.12 * sx} {0.12 * sy} -0.045" size="0.012" rgba="{carbon}"/>']
    # the 100 g package: parked out of sight until it is put on the drone
    px, py = PACKAGE_POS[0], PACKAGE_POS[1]
    g += [f'<geom name="pkg_box" type="box" pos="{px} {py} {HIDDEN_Z}" size="0.062 0.062 0.042" rgba="0.72 0.52 0.30 1" {ghost}/>',
          f'<geom name="pkg_tape1" type="box" pos="{px} {py} {HIDDEN_Z}" size="0.0635 0.013 0.0435" rgba="0.96 0.96 0.94 1" {ghost}/>',
          f'<geom name="pkg_tape2" type="box" pos="{px} {py} {HIDDEN_Z}" size="0.013 0.0635 0.0438" rgba="0.96 0.96 0.94 1" {ghost}/>']
    return "\n      ".join(g)


_GROUND_CACHE: dict[str, bytes] = {}


def _ground_png(layout: dict) -> bytes:
    """Drawing the ground takes a second or two, so a Restart reuses it."""
    key = json.dumps(layout, sort_keys=True, default=str)
    if key not in _GROUND_CACHE:
        png = io.BytesIO()
        render_terrain(layout).save(png, format="PNG")
        _GROUND_CACHE[key] = png.getvalue()
    return _GROUND_CACHE[key]


def build_xml(layout: dict, seed_for_style: int = 1) -> tuple[str, dict]:
    rng = np.random.default_rng(layout["seed"] + seed_for_style)
    hx, hy = cell_to_xy(layout["home"])
    assets = {"ground.png": _ground_png(layout)}
    xml = f"""
<mujoco model="rescue_town">
  <option timestep="0.002" gravity="0 0 -9.81" integrator="implicitfast"/>
  <statistic center="0 0 1" extent="9"/>
  <visual>
    <global offwidth="960" offheight="960"/>
    <headlight ambient="0.42 0.42 0.42" diffuse="0.40 0.40 0.40" specular="0 0 0"/>
    <quality shadowsize="4096"/>
    <map shadowclip="0.6" shadowscale="0.5" znear="0.005"/>
    <rgba haze="0.82 0.78 0.72 1"/>
  </visual>
  <asset>
    <texture name="sky" type="skybox" builtin="gradient" rgb1="0.80 0.86 0.92" rgb2="0.96 0.93 0.88" width="64" height="256"/>
    <texture name="ground_tex" type="2d" file="ground.png"/>
    <material name="ground_mat" texture="ground_tex" texuniform="false" reflectance="0"/>
  </asset>
  <worldbody>
    <light name="sun" pos="-6 -8 14" dir="0.4 0.5 -1" directional="true" diffuse="0.55 0.55 0.5" specular="0 0 0" castshadow="true"/>
    <geom name="ground" type="plane" size="{GROUND_HALF:.4f} {GROUND_HALF:.4f} 0.1" material="ground_mat"/>
    <geom name="home_pad" type="cylinder" pos="{hx:.3f} {hy:.3f} 0.005" size="0.30 0.005" rgba="0.95 0.95 0.95 1" contype="0" conaffinity="0"/>
    {_building_xml(layout, rng)}
    {_survivor_xml(layout)}
    {_tree_xml(layout)}
    <body name="drone" pos="{hx:.3f} {hy:.3f} {HOME_Z}">
      <freejoint name="drone_free"/>
      <inertial pos="0 0 0" mass="{DRONE_MASS}" diaginertia="0.0060 0.0060 0.0105"/>
      {_drone_xml()}
    </body>
  </worldbody>
</mujoco>"""
    return xml, assets
