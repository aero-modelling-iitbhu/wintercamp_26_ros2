"""Stylised top-down arena renderer (flat colours, no GPU needed).

Everything is drawn at SUPERSAMPLE x resolution and scaled down, so edges are smooth.

  render_arena(layout)              Task 1 image, 960 x 960
  render_arena(layout, hidden=True) + dust haze, wall shadows, sensor noise (hidden test)
  render_arena(layout, poster=True) the same picture at 3x size (for posters / slides)
  render_terrain(layout)            no survivors; the ground texture used in the 3-D sim
"""
from __future__ import annotations

import os as _os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from .grid import CELL_PX, IMG_PX, MARGIN_PX, N, cell_centre_px, parse_cell

CLUB_NAME = "Aeromodelling Club IIT BHU"
_DEFAULT_LOGO = _os.path.join(_os.path.dirname(__file__), "..", "assets", "logo.png")
LOGO_PATH = _DEFAULT_LOGO if _os.path.exists(_DEFAULT_LOGO) else None

SUPERSAMPLE = 2          # quality of anti-aliasing (3 is used for poster renders)
POSTER_SUPERSAMPLE = 3

# Survivor colours (very saturated): critical = RED, stable = YELLOW.  The terrain is dusty and dull,
# so a survivor is always far more vivid than anything on the ground.
CRITICAL_RGB = (235, 35, 35)
STABLE_RGB = (255, 214, 0)
SKIN = (226, 184, 146)
HAIR = (58, 44, 34)


# --------------------------------------------------------------------- helpers
class _Pen:
    """ImageDraw wrapper: takes 960-px coordinates, draws at supersampled scale, blends alpha.

    `origin` shifts coordinates, so a pen can draw on a cropped layer (used to clip the
    ground features at the grid edge).
    """

    def __init__(self, img, k, origin=(0, 0)):
        self.img, self.k, self.origin = img, k, origin
        self.d = ImageDraw.Draw(img)

    def _p(self, x, y):
        return (x - self.origin[0]) * self.k, (y - self.origin[1]) * self.k

    def pts(self, p):
        return [self._p(x, y) for x, y in p]

    def _blend(self, pts, draw_fn):
        """Draw a translucent shape on a small temporary layer and alpha-composite it."""
        xs, ys = [q[0] for q in pts], [q[1] for q in pts]
        W, H = self.img.size
        x0, y0 = max(0, int(min(xs)) - 4), max(0, int(min(ys)) - 4)
        x1, y1 = min(W, int(max(xs)) + 5), min(H, int(max(ys)) + 5)
        if x1 <= x0 or y1 <= y0:
            return
        layer = Image.new("RGBA", (x1 - x0, y1 - y0), (0, 0, 0, 0))
        draw_fn(ImageDraw.Draw(layer), x0, y0)
        self.img.alpha_composite(layer, (x0, y0))

    @staticmethod
    def _translucent(c):
        return c is not None and len(c) == 4 and c[3] < 255

    def rect(self, box, fill=None, outline=None, width=1):
        x0, y0, x1, y1 = box
        a, b = self._p(x0, y0), self._p(x1, y1)
        if self._translucent(fill):
            self._blend([a, b], lambda d, ox, oy: d.rectangle([a[0] - ox, a[1] - oy, b[0] - ox, b[1] - oy], fill=fill))
        else:
            self.d.rectangle([*a, *b], fill=fill, outline=outline, width=max(1, int(width * self.k)))

    def ellipse(self, box, fill=None, outline=None, width=1):
        x0, y0, x1, y1 = box
        a, b = self._p(x0, y0), self._p(x1, y1)
        if self._translucent(fill):
            self._blend([a, b], lambda d, ox, oy: d.ellipse([a[0] - ox, a[1] - oy, b[0] - ox, b[1] - oy], fill=fill))
        else:
            self.d.ellipse([*a, *b], fill=fill, outline=outline, width=max(1, int(width * self.k)))

    def circle(self, cx, cy, r, **kw):
        self.ellipse([cx - r, cy - r, cx + r, cy + r], **kw)

    def poly(self, p, fill=None, outline=None):
        q = self.pts(p)
        if self._translucent(fill):
            self._blend(q, lambda d, ox, oy: d.polygon([(x - ox, y - oy) for x, y in q], fill=fill))
        else:
            self.d.polygon(q, fill=fill, outline=outline)

    def line(self, p, fill, width=1, round_caps=False):
        q = self.pts(p)
        w = max(1, int(width * self.k))
        if self._translucent(fill):
            def f(d, ox, oy):
                d.line([(x - ox, y - oy) for x, y in q], fill=fill, width=w, joint="curve")
            self._blend(q, f)
            return
        self.d.line(q, fill=fill, width=w, joint="curve")
        if round_caps:
            r = w / 2
            for x, y in (q[0], q[-1]):
                self.d.ellipse([x - r, y - r, x + r, y + r], fill=fill)

    def text(self, xy, txt, fill, font):
        self.d.text(self._p(*xy), txt, fill=fill, font=font)


def _font(size, bold=False):
    for name in (("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"),):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default()


def _noise(rng, size, scale):
    scale = max(1, scale)
    a = rng.random((size // scale + 2, size // scale + 2))
    im = Image.fromarray((a * 255).astype("uint8")).resize((size, size), Image.BICUBIC)
    return np.asarray(im, dtype=np.float32) / 255.0


def _smooth(points, rounds=3):
    """Chaikin corner cutting -> smooth curve through a rough polyline."""
    pts = list(points)
    for _ in range(rounds):
        out = [pts[0]]
        for (x0, y0), (x1, y1) in zip(pts[:-1], pts[1:]):
            out += [(0.75 * x0 + 0.25 * x1, 0.75 * y0 + 0.25 * y1),
                    (0.25 * x0 + 0.75 * x1, 0.25 * y0 + 0.75 * y1)]
        out.append(pts[-1])
        pts = out
    return pts


def _cell_box(cell):
    c, r = parse_cell(cell)
    x0 = MARGIN_PX + c * CELL_PX
    y0 = MARGIN_PX + r * CELL_PX
    return x0, y0, x0 + CELL_PX, y0 + CELL_PX


# --------------------------------------------------------------------- terrain
def _terrain(rng, size_px, k):
    size = size_px * k
    n = (_noise(rng, size, 60 * k) * 0.5 + _noise(rng, size, 20 * k) * 0.3
         + _noise(rng, size, 6 * k) * 0.2)
    dust = np.array([178, 152, 122], dtype=np.float32)       # dusty brown
    grey = np.array([150, 142, 134], dtype=np.float32)       # rubble grey
    moss = np.array([128, 130, 96], dtype=np.float32)        # dull olive (low saturation)
    t = n[..., None]
    img = dust * (1 - t) + grey * t
    patch = _noise(rng, size, 140 * k)
    edge = np.clip((patch - 0.60) / 0.07, 0, 1)[..., None]    # soft-edged patches
    mossy = moss * (0.82 + 0.3 * t)
    img = img * (1 - edge) + mossy * edge
    grain = rng.normal(0, 2.2, (size, size, 1)).astype(np.float32)   # fine grain
    img = img + grain
    return Image.fromarray(img.clip(0, 255).astype("uint8")).convert("RGBA")


def _road(pen, rel, rng):
    span = N * CELL_PX
    pts = [(MARGIN_PX + x * span, MARGIN_PX + y * span) for x, y in rel]
    for i, j in ((0, 1), (-1, -2)):                    # run the road off the edge of the map
        (ax, ay), (bx, by) = pts[i], pts[j]
        L = float(np.hypot(ax - bx, ay - by)) or 1.0
        ext = (ax + (ax - bx) / L * 60, ay + (ay - by) / L * 60)
        pts.insert(0, ext) if i == 0 else pts.append(ext)
    path = _smooth(pts, 3)
    pen.line(path, (74, 70, 68, 255), width=28, round_caps=True)         # kerb / edge
    pen.line(path, (108, 104, 102, 255), width=22, round_caps=True)      # asphalt
    # dashed centre line
    acc, on = 0.0, True
    seg = []
    for (x0, y0), (x1, y1) in zip(path[:-1], path[1:]):
        L = float(np.hypot(x1 - x0, y1 - y0))
        acc += L
        seg.append(((x0, y0), (x1, y1)))
        if acc >= (12 if on else 10):
            if on:
                pen.line([seg[0][0], seg[-1][1]], (206, 196, 150, 255), width=1.6)
            seg, acc, on = [], 0.0, not on


def _crack(pen, x, y, rng, depth=5):
    pts = [(x, y)]
    ang = rng.uniform(0, 2 * np.pi)
    for _ in range(depth):
        ang += rng.uniform(-0.55, 0.55)
        step = rng.uniform(9, 20)
        x = min(max(x + step * np.cos(ang), MARGIN_PX), MARGIN_PX + N * CELL_PX)
        y = min(max(y + step * np.sin(ang), MARGIN_PX), MARGIN_PX + N * CELL_PX)
        pts.append((x, y))
    sm = _smooth(pts, 1)
    pen.line(sm, (170, 156, 140, 120), width=3.4)          # soft light lip
    pen.line(sm, (62, 54, 48, 255), width=1.3)             # dark crack


# ------------------------------------------------------------------- buildings
def _shadow(pen, box, dx=8, dy=8, a=70):
    x0, y0, x1, y1 = box
    pen.poly([(x0 + dx, y0 + dy), (x1 + dx, y0 + dy), (x1 + dx, y1 + dy), (x0 + dx, y1 + dy)], fill=(0, 0, 0, a))


def _standing(pen, cell, rng):
    x0, y0, x1, y1 = _cell_box(cell)
    p = 8
    box = (x0 + p, y0 + p, x1 - p, y1 - p)
    _shadow(pen, box, 7, 7, 80)
    pen.rect(box, fill=(84, 88, 96, 255))
    inner = (x0 + p + 5, y0 + p + 5, x1 - p - 5, y1 - p - 5)
    pen.rect(inner, fill=(122, 128, 138, 255))
    ix0, iy0, ix1, iy1 = inner
    pen.line([(ix0, iy0), (ix1, iy1)], (96, 100, 110, 255), width=1.6)       # roof ridge
    pen.line([(ix0, iy1), (ix1, iy0)], (96, 100, 110, 255), width=1.6)
    pen.line([(ix0, iy0), (ix1, iy0)], (168, 174, 184, 255), width=1.6)      # bevel highlight
    pen.line([(ix0, iy0), (ix0, iy1)], (168, 174, 184, 255), width=1.6)
    pen.line([(ix0, iy1), (ix1, iy1)], (70, 74, 82, 255), width=1.6)         # bevel shade
    pen.line([(ix1, iy0), (ix1, iy1)], (70, 74, 82, 255), width=1.6)
    cx, cy = (ix0 + ix1) / 2 + rng.uniform(-6, 6), (iy0 + iy1) / 2 + rng.uniform(-6, 6)
    pen.rect((cx - 5, cy - 4, cx + 5, cy + 4), fill=(150, 156, 166, 255), outline=(70, 74, 82, 255))   # rooftop unit


def _slab(pen, cx, cy, w, h, a, shade, lift=2):
    corners = [(cx + dx * np.cos(a) - dy * np.sin(a), cy + dx * np.sin(a) + dy * np.cos(a))
               for dx, dy in ((-w, -h), (w, -h), (w, h), (-w, h))]
    pen.poly([(x + lift, y + lift) for x, y in corners], fill=(0, 0, 0, 70))               # shadow
    pen.poly(corners, fill=(shade, shade - 6, shade - 12, 255), outline=(52, 48, 44, 255))


def _debris(pen, rng, x0, y0, x1, y1, n):
    for _ in range(n):
        cx = rng.uniform(x0, x1); cy = rng.uniform(y0, y1)
        s = int(rng.integers(90, 156))
        pen.circle(cx, cy, rng.uniform(1.2, 3.2), fill=(s, s - 6, s - 12, 255))


def _collapsed(pen, cell, kind, rng):
    """Four kinds of ruin: 0 pancake, 1 tilted slabs, 2 rubble heap, 3 wall remnant."""
    x0, y0, x1, y1 = _cell_box(cell)
    box = (x0 + 4, y0 + 4, x1 - 4, y1 - 4)
    _shadow(pen, box, 6, 6, 70)
    pen.rect(box, fill=(70, 64, 60, 255))
    cx0, cy0 = (x0 + x1) / 2, (y0 + y1) / 2
    if kind == 0:                                            # pancake: floors stacked flat
        for i in range(4):
            shade = 108 + 12 * i
            _slab(pen, cx0 + rng.uniform(-4, 4), cy0 + rng.uniform(-4, 4) - i * 1.5,
                  25 - i * 2, 22 - i * 2, rng.uniform(-0.18, 0.18), shade, lift=2 + i)
        for _ in range(3):
            pen.line([(cx0 + rng.uniform(-20, 20), cy0 + rng.uniform(-20, 20)),
                      (cx0 + rng.uniform(-20, 20), cy0 + rng.uniform(-20, 20))], (52, 48, 44, 255), width=1.2)
        _debris(pen, rng, x0 + 6, y0 + 6, x1 - 6, y1 - 6, 8)
    elif kind == 1:                                          # tilted slabs
        for _ in range(11):
            _slab(pen, rng.uniform(x0 + 14, x1 - 14), rng.uniform(y0 + 14, y1 - 14),
                  rng.uniform(9, 22), rng.uniform(5, 12), rng.uniform(0, np.pi), int(rng.integers(98, 158)))
        _debris(pen, rng, x0 + 8, y0 + 8, x1 - 8, y1 - 8, 12)
    elif kind == 2:                                          # rubble heap of rounded chunks
        for _ in range(30):
            r = rng.uniform(3.5, 8.5)
            ang = rng.uniform(0, 2 * np.pi); dist = abs(rng.normal(0, 13))
            px, py = cx0 + dist * np.cos(ang), cy0 + dist * np.sin(ang)
            sh = int(rng.integers(104, 168))
            pen.circle(px + 1.5, py + 1.5, r, fill=(0, 0, 0, 60))
            pen.circle(px, py, r, fill=(sh, sh - 6, sh - 12, 255), outline=(60, 54, 50, 255))
        for _ in range(3):
            pen.circle(cx0 + rng.uniform(-14, 14), cy0 + rng.uniform(-14, 14), rng.uniform(9, 15),
                       fill=(205, 190, 162, 40))
    else:                                                    # wall remnant: one wall still stands
        side = int(rng.integers(0, 2))
        wy = y0 + 13 if side == 0 else y1 - 13
        pen.rect((x0 + 8, wy - 4, x1 - 14, wy + 4), fill=(0, 0, 0, 70))
        pen.rect((x0 + 8, wy - 5, x1 - 16, wy + 3), fill=(132, 126, 120, 255), outline=(60, 56, 52, 255))
        pen.line([(x0 + 10, wy - 3), (x1 - 18, wy - 3)], (176, 170, 160, 255), width=1.4)
        for _ in range(6):
            _slab(pen, rng.uniform(x0 + 14, x1 - 14), rng.uniform(y0 + 20, y1 - 20) if side == 0 else
                  rng.uniform(y0 + 14, y1 - 22), rng.uniform(8, 16), rng.uniform(4, 9),
                  rng.uniform(0, np.pi), int(rng.integers(100, 150)))
        _debris(pen, rng, x0 + 6, y0 + 6, x1 - 6, y1 - 6, 10)
    for _ in range(3):                                       # bent rebar
        ax, ay = rng.uniform(x0 + 10, x1 - 10), rng.uniform(y0 + 10, y1 - 10)
        pen.line([(ax, ay), (ax + rng.uniform(-14, 14), ay + rng.uniform(-14, 14))], (40, 34, 30, 255), width=1.3)
    for _ in range(2):                                       # dust
        pen.circle(rng.uniform(x0 + 10, x1 - 10), rng.uniform(y0 + 10, y1 - 10), rng.uniform(8, 14),
                   fill=(200, 186, 160, 36))
    # a few chunks that rolled outside the footprint
    for _ in range(6):
        ang = rng.uniform(0, 2 * np.pi); dist = rng.uniform(38, 52)
        s_ = int(rng.integers(98, 150))
        pen.circle(cx0 + dist * np.cos(ang), cy0 + dist * np.sin(ang), rng.uniform(1.5, 3.5),
                   fill=(s_, s_ - 6, s_ - 12, 255))


def _tree(pen, cell, dx, dy, r):
    cx0, cy0 = cell_centre_px(cell)
    cx, cy, R = cx0 + dx * CELL_PX, cy0 + dy * CELL_PX, r * CELL_PX
    pen.circle(cx + 5, cy + 6, R, fill=(0, 0, 0, 62))                                    # shadow
    pen.circle(cx, cy, R, fill=(38, 94, 46, 255), outline=(26, 66, 34, 255), width=1)    # canopy base
    for ox, oy, f in ((-0.28, -0.3, 0.62), (0.3, -0.12, 0.52), (-0.08, 0.3, 0.55)):
        pen.circle(cx + ox * R, cy + oy * R, R * f, fill=(54, 120, 60, 255))             # lumps
    pen.circle(cx - 0.3 * R, cy - 0.34 * R, R * 0.3, fill=(92, 158, 84, 255))            # highlight


# ------------------------------------------------------------------- survivors
def _survivor(pen, cell, kind, rng):
    cx, cy = cell_centre_px(cell)
    cx += rng.uniform(-4, 4); cy += rng.uniform(-4, 4)
    rgb = CRITICAL_RGB if kind == "critical" else STABLE_RGB
    jacket = rgb + (255,)
    dark = tuple(int(c * 0.62) for c in rgb) + (255,)
    pen.circle(cx, cy, 30, fill=rgb + (34,))                          # soft halo
    pen.circle(cx + 3, cy + 5, 13, fill=(0, 0, 0, 70))               # shadow
    pen.circle(cx, cy, 27, outline=jacket, width=4)                   # beacon ring
    if kind == "critical":                                            # waving arms
        for sx in (-1, 1):
            pen.line([(cx + sx * 9, cy + 2), (cx + sx * 23, cy - 19)], jacket, width=6, round_caps=True)
            pen.circle(cx + sx * 23, cy - 19, 4.2, fill=SKIN + (255,))
    else:                                                             # arms down
        for sx in (-1, 1):
            pen.line([(cx + sx * 9, cy + 2), (cx + sx * 17, cy + 11)], jacket, width=6, round_caps=True)
            pen.circle(cx + sx * 17, cy + 11, 4.0, fill=SKIN + (255,))
    pen.ellipse([cx - 13, cy - 8, cx + 13, cy + 15], fill=jacket, outline=dark, width=1.3)   # jacket
    pen.line([(cx - 9, cy + 3), (cx + 9, cy + 3)], (255, 255, 255, 190), width=1.8)           # reflective strip
    pen.circle(cx, cy - 3, 7.5, fill=HAIR + (255,))                                           # head (top view)
    pen.circle(cx, cy - 3, 4.2, fill=SKIN + (255,))


def _corner_markers(pen):
    s = 50
    pats = [(0b10110, 0b01001, 0b11010, 0b00101, 0b10011),
            (0b01101, 0b10010, 0b00111, 0b11000, 0b01110),
            (0b11001, 0b00110, 0b10101, 0b01010, 0b11100),
            (0b00111, 0b11001, 0b01100, 0b10011, 0b01001)]
    pos = [(4, 4), (IMG_PX - s - 4, 4), (4, IMG_PX - s - 4), (IMG_PX - s - 4, IMG_PX - s - 4)]
    for (x, y), pat in zip(pos, pos and pats):
        pen.rect((x, y, x + s, y + s), fill=(25, 25, 28, 255))
        u = (s - 10) / 5
        for ri, row in enumerate(pat):
            for ci in range(5):
                if (row >> (4 - ci)) & 1:
                    pen.rect((x + 5 + ci * u, y + 5 + ri * u, x + 5 + (ci + 1) * u, y + 5 + (ri + 1) * u),
                             fill=(235, 235, 235, 255))


def _branding(img, k):
    pen = _Pen(img, k)
    text_x = MARGIN_PX + 70
    if LOGO_PATH:
        logo = Image.open(LOGO_PATH).convert("RGB")
        h = 50 * k
        logo = logo.resize((int(logo.width * h / logo.height), int(h)), Image.LANCZOS)
        img.paste(logo, (MARGIN_PX * k, (IMG_PX - MARGIN_PX + 5) * k))
        text_x = MARGIN_PX + logo.width / k + 16
    pen.text((text_x, IMG_PX - 44), CLUB_NAME, (40, 40, 46, 255), _font(22 * k, bold=True))


# ------------------------------------------------------------------------ main
def _build(layout, with_survivors, hidden, k, objects=True):
    rng = np.random.default_rng(layout["seed"] * 7 + 1)
    span = N * CELL_PX
    big = IMG_PX * k
    ground = _terrain(rng, span, k)                        # everything on the ground clips at the grid edge
    gpen = _Pen(ground, k, origin=(MARGIN_PX, MARGIN_PX))
    for rel in ([(0, 0.62), (0.35, 0.55), (0.6, 0.7), (1, 0.66)],
                [(0.42, 0), (0.45, 0.4), (0.55, 0.7), (0.5, 1)]):
        _road(gpen, rel, rng)
    for _ in range(16):
        x, y = rng.uniform(0, span, 2) + MARGIN_PX
        _crack(gpen, x, y, rng)
    for c in (layout["standing"] if objects else []):
        _standing(gpen, c, rng)
    for c in (layout["collapsed"] if objects else []):
        col, row = parse_cell(c)
        _collapsed(gpen, c, layout.get("rubble_types", {}).get(c, 1),
                   np.random.default_rng(layout["seed"] * 1000 + col * 12 + row))
    for t in (layout.get("trees", []) if objects else []):
        _tree(gpen, t["cell"], t["dx"], t["dy"], t["r"])
    if hidden:                                             # long shadows from walls
        for c in layout["standing"] + layout["collapsed"]:
            x0, y0, x1, y1 = _cell_box(c)
            gpen.poly([(x1 - 8, y0 + 8), (x1 + 38, y0 + 40), (x1 + 38, y1 + 30), (x1 - 8, y1 - 8)],
                      fill=(0, 0, 0, 90))
    canvas = Image.new("RGBA", (big, big), (244, 242, 238, 255))
    canvas.paste(ground, (MARGIN_PX * k, MARGIN_PX * k))
    pen = _Pen(canvas, k)

    for gi in range(N + 1):                                # grid lines
        p = MARGIN_PX + gi * CELL_PX
        pen.line([(p, MARGIN_PX), (p, MARGIN_PX + span)], (238, 234, 226, 190), width=1)
        pen.line([(MARGIN_PX, p), (MARGIN_PX + span, p)], (238, 234, 226, 190), width=1)
    font = _font(15 * k)
    for i in range(N):                                     # column letters / row numbers
        cx = MARGIN_PX + i * CELL_PX + CELL_PX // 2
        pen.text((cx - 4, MARGIN_PX - 21), "ABCDEFGHIJKL"[i], (60, 60, 66, 255), font)
        pen.text((MARGIN_PX - 22, MARGIN_PX + i * CELL_PX + CELL_PX // 2 - 9), str(i + 1),
                 (60, 60, 66, 255), font)
    hx, hy = cell_centre_px(layout["home"])                # landing pad
    pen.circle(hx, hy, 25, fill=(255, 255, 255, 40))
    pen.circle(hx, hy, 24, outline=(250, 250, 250, 255), width=3)
    pen.text((hx - 7, hy - 11), "H", (250, 250, 250, 255), _font(17 * k, bold=True))
    if with_survivors:
        for s in layout["survivors"]:
            _survivor(pen, s["cell"], s["kind"], rng)
    _corner_markers(pen)
    out = canvas.convert("RGB")
    _branding(out, k)
    return out


def _haze(img, seed):
    a = np.asarray(img, dtype=np.float32)
    grey = a.mean(axis=2, keepdims=True)
    a = grey + (a - grey) * 0.62                           # desaturate (dust haze)
    a = a * 0.86 + np.array([52, 46, 38])                  # warm dusty veil
    a += np.random.default_rng(seed + 5).normal(0, 4.0, a.shape)
    return Image.fromarray(a.clip(0, 255).astype("uint8")).filter(ImageFilter.GaussianBlur(0.7))


def render_arena(layout: dict, hidden: bool = False, poster: bool = False) -> Image.Image:
    big = _build(layout, True, hidden, POSTER_SUPERSAMPLE if poster else SUPERSAMPLE)
    if poster:
        return big
    img = big.resize((IMG_PX, IMG_PX), Image.LANCZOS)
    return _haze(img, layout["seed"]) if hidden else img


def render_terrain(layout: dict, out_px: int = 1920) -> Image.Image:
    """Ground texture for the 3-D sim (no survivors; higher resolution for crisp floors)."""
    big = _build(layout, False, False, SUPERSAMPLE, objects=False)    # the 3-D sim adds its own objects
    return big.resize((out_px, out_px), Image.LANCZOS)
