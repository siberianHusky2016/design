"""Validate Gold #2 geometry before printing. This does not test mechanical strength."""

import numpy as np

import check_gold_2_axles as axles
import check_gold_2_stem as joint
import check_gold_2_support as support
import check_gold_2_wires as wires
import gold_2 as kit

# isort: split
from cams.MildcountryV2 import verify


def motion(*, kit=kit):
    for gaps in wires.STACKS:
        pieces = kit.build(gaps) + kit.hardware()
        assert len(pieces) == 15
        for t in np.linspace(0, 1, 125):
            matrices = kit.transforms(t, gaps)
            bodies = verify.assembled(pieces, matrices)
            verify.interference(pieces, bodies, t)
            if t == 0:
                assert np.allclose(matrices, [p.matrix for p in pieces])
        print(f"125 rigid poses clear, stack gaps {np.round(gaps, 2)} mm", flush=True)


def check():
    for part in kit.build():
        mesh = kit.mesh(part.solid)
        mesh.merge_vertices()
        assert mesh.is_volume and mesh.body_count == 1 and mesh.area_faces.min() > 0, (
            part.name
        )
    body, ink = kit.grip.trigger_materials()
    assert kit.mesh(ink[2]).body_count == 11
    assert (body[2] ^ ink[2]).volume() < 1e-6
    assert abs((body[2] + ink[2]).volume() - kit.grip.trigger().volume()) < 1e-5
    for h in (-1, 1):
        p = kit.grip.wire_path(kit.GOLD, 0, 1, h)
        print(
            "Inner" if h < 0 else "Outer", "wire marks", kit.grip.marks(p)[0].round(1)
        )
    support.check()
    axles.check()
    joint.check_assembly()
    joint.check_grip()
    motion()
    wires.check()


if __name__ == "__main__":
    check()
