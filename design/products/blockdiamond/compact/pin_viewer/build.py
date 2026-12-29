"""Export the actual retaining-pin sections and deformation law into an SVG study."""

import argparse
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import shapely as sh

from design.components.hardware import wire
from design.core.validation import sweep_wire

from ...fit import cam as stem
from .. import cam
from .. import snap_guide as j

HERE = Path(__file__).resolve().parent
OUT = cam.OUT.parent / "snap-guide" / "viewer"


def paths(g, end=False):
    """Guide datum is the pin centerline. Keep interior rings for even-odd fills."""
    if end:
        q = g.rotate((90, 0, 0)).slice(-stem.ANCHOR).to_polygons()
    else:
        q = g.slice(0).to_polygons()
    curves = []
    for pts in q:
        xy = pts * [1, -1] if end else pts + [0, stem.ANCHOR]
        a = sh.Polygon(xy).simplify(0.002) & sh.box(-8, -10.2, 8, 10.2)
        for part in sh.get_parts(a):
            if part.area > 1e-6:
                for ring in (part.exterior, *part.interiors):
                    curves.append(np.asarray(ring.coords)[:-1].round(5).tolist())
    return curves


def dynamic(g, squeeze):
    # Split each straight segment before applying the same displacement field
    # as the solid sweep. An affine interpolation is exact for this beam law.
    output = []
    for line in paths(g):
        pts = np.asarray(sh.segmentize(sh.LinearRing(line), 0.09).coords)[:-1]
        p = np.column_stack((pts, np.zeros(len(pts)))) - [0, stem.ANCHOR, 0]
        finish = j.bend(p.copy(), squeeze)
        mid = j.bend(p.copy(), squeeze * 0.5)
        assert np.allclose(mid, (finish + p) / 2, atol=1e-6)
        output.append(np.column_stack((pts, (finish - p)[:, :2])).round(5).tolist())
    return output


def export():
    guide, rail, pin = j.guide(), j.rail(), j.pin()
    c = stem.fan_curve()
    tilt = np.degrees(np.arctan(stem.TILT_Z))
    # Sweep in the same nearly planar frame used for the four CAD cutters.
    ct, st = np.cos(np.radians(tilt)), np.sin(np.radians(tilt))
    rot = np.array([[1, 0, 0], [0, ct, -st], [0, st, ct]])
    strand = sweep_wire(c @ rot, wire.WIRE).rotate((tilt, 0, 0))
    section = paths(strand, True)
    assert len(section) == 1
    wires = [
        (np.asarray(section[0]) * [i, k]).tolist() for i in (-1, 1) for k in (-1, 1)
    ]
    # Positive travel is the distance remaining between the head and its seat.
    gap = round(pin.bounding_box()[3] - guide.bounding_box()[0] + 0.75, 3)
    positions = np.arange(0, round(gap * 1000) + 1) / 1000
    flex = np.array([j.squeeze(float(x)) for x in positions], dtype=float)
    assert min(flex) >= 0 and max(flex) > 0 and flex[0] == flex[-1] == 0
    compressed = j.SQUEEZE
    assert compressed >= max(flex)
    # Preserve the exact entry/exit samples and simplify each linear interval.
    trace = sh.LineString(np.c_[positions, flex]).simplify(0.00001)
    data = {
        "guide": paths(guide),
        "rail": paths(rail),
        "pin": dynamic(pin, compressed),
        "across": {
            "guide": paths(guide, True),
            "rail": paths(rail, True),
            "pin": paths(pin, True),
            "wires": wires,
        },
        "profile": np.asarray(trace.coords).round(6).tolist(),
        "move": gap,
        "bend": round(compressed, 6),
        "nominal": round(max(flex), 6),
        "head": round(pin.bounding_box()[0], 4),
        "tip": round(pin.bounding_box()[3], 4),
        "back": round(guide.bounding_box()[0], 4),
        "front": round(guide.bounding_box()[3], 4),
        "shoulder": j.SHOULDER,
        "ledge": j.LEDGE,
        "play": j.PLAY,
        "lip": j.TIP,
        "neck": j.SHAFT,
        "mouth": j.THROAT,
        "land": j.LAND,
        "root": j.ROOT,
        "seat": j.SEAT,
        "nose": j.NOSE,
        "shaftGap": j.GAP,
        "tipWell": j.TIP_WELL,
    }
    return data


def build(inline, renderer):
    raw = export()
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "pin-sections.json").write_text(json.dumps(raw, separators=(",", ":")))
    text = (
        (HERE / "section.html.in")
        .read_text()
        .replace("__SECTION_DATA__", json.dumps(raw, separators=(",", ":")))
        .replace("/*__ENGINE__*/", (HERE / "pin.js").read_text())
    )
    assert len(text.encode()) < 1_000_000 and chr(92) + "n" not in text
    assert chr(92) + '"' not in text
    inline.write_text(text)
    assert inline.read_text() == text
    subprocess.run(
        [
            sys.executable,
            str(renderer),
            str(inline),
            str(OUT / "Blue-03-guide.html"),
            "--title",
            "BlockDiamond B4 Blue .3 · Guide pin 04",
            "--force",
        ],
        check=True,
    )
    print(inline, len(text.encode()))
    print(
        {
            k: v
            for k, v in raw.items()
            if k not in ("guide", "rail", "pin", "across", "profile")
        }
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inline", type=Path)
    parser.add_argument("renderer", type=Path)
    args = parser.parse_args()
    build(args.inline, args.renderer)
