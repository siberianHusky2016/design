"""Read the existing Friend ring and bars directly from the OpenSCAD artwork."""

import ast
import re
from functools import lru_cache
from pathlib import Path

from shapely import Polygon, affinity, box

ARTWORK = Path(__file__).resolve().parents[3] / "shared/artwork.scad"


def _module(source, name):
    """Select one of the simple planar modules in shared/artwork.scad."""
    match = re.search(rf"module\s+{name}\s*\(\s*\)\s*\{{([^{{}}]+)\}}", source)
    if not match:
        raise ValueError(f"Missing artwork module {name}")
    return match[1]


@lru_cache(None)
def emblem():
    """Centered, unscaled front view. Retain the original ring and bar dimensions."""
    source = ARTWORK.read_text()
    layout = _module(source, "friend_top_emblem")
    positions = {
        name: ast.literal_eval(offset)
        for offset, name in re.findall(
            r"translate\((\[[^\]]+\])\)\s*friend_glyph_emblem_(\w+)\(", layout
        )
    }
    ring = _module(source, "friend_glyph_emblem_ring")
    points = ast.literal_eval(
        ring.split("points =")[1].split("paths =")[0].strip().rstrip(",")
    )
    outer, inner = [
        points[int(lo) : int(hi) + 1] for lo, hi in re.findall(r"\[(\d+):(\d+)\]", ring)
    ]
    outline = affinity.translate(Polygon(outer, [inner]), *positions["ring"])
    for name in ("lower_bar", "upper_bar"):
        x, y = positions[name]
        bar = _module(source, "friend_glyph_emblem_" + name)
        w, h = ast.literal_eval(bar.split("square(")[1].split(")")[0])
        outline |= box(x, y, x + w, y + h)
    return outline
