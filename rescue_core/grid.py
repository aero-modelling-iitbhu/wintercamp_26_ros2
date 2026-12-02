"""Grid convention used everywhere (Task 1 answers, Task 3 helpers, scorers).

The arena is a 12 x 12 grid seen from above in the overhead image.
  * Columns A..L run LEFT -> RIGHT, rows 1..12 run TOP -> BOTTOM.
  * A cell is written column then row, e.g. "E4" (5th column, 4th row).

World frame (metres, used by the simulator):
  * x -> right in the image (east),  y -> up in the image (north),  z -> up.
  * The arena is centred on the origin; each cell is CELL_M metres wide.
"""
from __future__ import annotations

COLS = "ABCDEFGHIJKL"
N = 12
CELL_M = 1.0                      # metres per cell
ARENA_M = N * CELL_M

# Overhead image layout (pixels) -- shared by renderer and Task 1 helpers.
IMG_PX = 960
MARGIN_PX = 60
CELL_PX = 70                      # 12 * 70 = 840, + 2 * 60 = 960


def parse_cell(cell: str) -> tuple[int, int]:
    """'E4' -> (col_index=4, row_index=3)."""
    cell = cell.strip().upper()
    col, row = cell[0], int(cell[1:])
    if col not in COLS or not (1 <= row <= N):
        raise ValueError(f"bad cell {cell!r}")
    return COLS.index(col), row - 1


def make_cell(col_idx: int, row_idx: int) -> str:
    """(4, 3) -> 'E4'."""
    return f"{COLS[col_idx]}{row_idx + 1}"


def in_grid(col_idx: int, row_idx: int) -> bool:
    return 0 <= col_idx < N and 0 <= row_idx < N


def cell_to_xy(cell: str) -> tuple[float, float]:
    """Centre of a cell in world metres."""
    c, r = parse_cell(cell)
    x = (c + 0.5 - N / 2) * CELL_M
    y = (N / 2 - (r + 0.5)) * CELL_M
    return x, y


def xy_to_cell(x: float, y: float) -> str | None:
    """World metres -> cell name, or None if outside the arena."""
    c = int((x / CELL_M) + N / 2)
    r = int(N / 2 - (y / CELL_M))
    if x < -ARENA_M / 2 or y > ARENA_M / 2 or not in_grid(c, r):
        return None
    return make_cell(c, r)


def pixel_to_cell(px: float, py: float) -> str | None:
    """Pixel in the overhead image -> cell name (None if outside the grid)."""
    c = int((px - MARGIN_PX) // CELL_PX)
    r = int((py - MARGIN_PX) // CELL_PX)
    if px < MARGIN_PX or py < MARGIN_PX or not in_grid(c, r):
        return None
    return make_cell(c, r)


def cell_centre_px(cell: str) -> tuple[float, float]:
    c, r = parse_cell(cell)
    return MARGIN_PX + (c + 0.5) * CELL_PX, MARGIN_PX + (r + 0.5) * CELL_PX


def neighbours(cell: str) -> list[str]:
    """The 4 side-by-side cells (up, down, left, right) inside the grid."""
    c, r = parse_cell(cell)
    out = []
    for dc, dr in ((0, -1), (0, 1), (-1, 0), (1, 0)):
        if in_grid(c + dc, r + dr):
            out.append(make_cell(c + dc, r + dr))
    return out
