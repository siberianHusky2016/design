"""Desk model with the full grip, rear housing, grooved cam and convex saddle.

Use three M3 × 25 button heads. Seat the O-ring and remove tool 10 before
fitting the rear housing. A solid web blocks the channel. For display only.
"""

from dataclasses import replace
from functools import lru_cache

import numpy as np
from shapely.affinity import rotate
from shapely.ops import unary_union

from design.components.printing import bambu
from design.core.geometry import mesh_of
from design.core.viewer import ROOT

from . import check, clip, crown, fairing, formed, grip, grooved, printing, spring
from . import model as m

OUTPUT = ROOT / "build/grigri/refine"


@lru_cache(None)
def kit():
    parts = formed.kit().copy()
    parts[0] = replace(parts[0], body=fairing.locate(crown.chassis()))
    parts[1] = replace(parts[1], body=grip.handle())
    parts[5] = replace(parts[5], body=grooved.cam(formed.cam_plan()))
    return [*parts, fairing.shell(), crown.cap(), fairing.insert()]


def hardware():
    return list(m.hardware(rear_housing=True))


def check_assembly():
    parts = kit()
    check.cam_text(parts, formed.WINDOW, grooved.letters())
    clip.check(parts, hardware())
    check.stroke(parts, hardware())
    # Include all independent rotations, even unreachable poses. The sweep
    # uses one degree for the arm and a quarter degree for the whole cam.
    arm = unary_union(
        [rotate(grip.PLAN, a, origin=tuple(m.H)) for a in np.arange(m.UNFOLD + 1)]
    )
    sweep = unary_union(
        [rotate(arm, -a, origin=tuple(m.C)) for a in np.linspace(0, m.THROW, 161)]
    )
    # The farthest point moves at most 0.75 mm in half a degree on the
    # handle and less than 0.27 mm in half a step about the cam.
    gap = sweep.distance(fairing.PLAN)
    assert gap > 1.1, gap
    print(f"Minimum sampled handle-to-housing outline gap {gap:.3f} mm.")
    assert fairing.PLAN.buffer(-4).contains(fairing.logo())
    for part in parts[9:]:
        check.clear(part.body, grooved.letters().body, "inlay")
    # The locating peg, saddle and nut seat must slide into place axially.
    for z in np.linspace(0, 15, 31):
        check.clear(parts[9].body.translate((0, 0, -z)), parts[0].body, "housing peg")
        check.clear(parts[11].body.translate((0, 0, -z)), parts[9].body, "rear seat")
        check.clear(parts[10].body.translate((0, 0, z)), parts[0].body, "saddle")


def export():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    files = {}
    for p in [*kit(), m.guide_pin()]:
        solid = spring.printable() if p.group == "spring" else p.body
        if p.flip:
            solid = solid.rotate((180, 0, 0))
        files[p.name + ".stl"] = printing.stl(mesh_of(solid))
    bambu.archive(OUTPUT / "Contour-STL.zip", files)


if __name__ == "__main__":
    check_assembly()
    export()
