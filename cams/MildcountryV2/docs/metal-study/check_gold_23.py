"""Regression checks for the Gold #2 tabletop toy, including actual paint wells."""

import numpy as np
from shapely import affinity

import gold_23 as kit  # Load the pinned CAD before the older comparison helpers.

# isort: split
import check_gold_2 as original
import check_gold_23_support as support
import gold_2 as baseline
import gold_23_stem as g

# isort: split
from design.core.geometry import prism


def check_parts():
    old, new = baseline.build(), kit.build()
    assert len(new) == 13
    for n, (before, after) in enumerate(zip(old, new, strict=True), 1):
        assert before.name == after.name and before.color == after.color
        assert np.array_equal(before.matrix, after.matrix)
        mesh = kit.mesh(after.solid)
        mesh.merge_vertices()
        assert mesh.is_volume and mesh.body_count == 1 and mesh.area_faces.min() > 0, n
        materials = kit.materials(n)
        if n in (3, 5, 9, 12, 13):
            support.same_shape(after.solid, before.solid)
        if n == 3:
            # Check both physical volumes, including every letter of the inlay.
            for a, b in zip(materials, baseline.materials(n), strict=True):
                assert a[:2] == b[:2]
                assert (a[2] - b[2]).volume() < 1e-6
                assert (b[2] - a[2]).volume() < 1e-6
            assert kit.mesh(materials[1][2]).body_count == 11
        else:
            (volume,) = materials
            assert volume[2] is after.solid and kit.COLORS[volume[1]] == after.color
    assert kit.materials(1)[0][1] == "Black"
    print("13 watertight parts. V2.2 trigger, axles and spacers unchanged.")


def check_marks():
    """Check the engraved faces in assembly coordinates against the original artwork."""
    stem, _, trigger = kit.build()[:3]
    assert np.array_equal(stem.matrix[:3, 2], trigger.matrix[:3, 2])
    assert tuple(stem.matrix[:3, 2]) == (-1, 0, 0)
    badge, old_number, old_logo = baseline.stem._marks()
    # A person looking at the rear sees the reverse of the stem's horizontal axis.
    logo = affinity.scale(old_logo, xfact=-1, origin=(0, 0))
    size = affinity.scale(old_number, xfact=-1, origin=(0, 0))
    assert np.isclose(size.bounds[3] - size.bounds[1], 6)
    assert len(logo.interiors) == 3  # Ring crossed by two separate bars.
    front, back = g.SIDE + 3.2, g.SIDE - 3.2
    reference = prism(logo, 0.6, front - 0.6) + prism(size, 0.6, back)
    removed = baseline.stem.stem() - stem.solid
    assert abs((removed - reference).volume()) < 1e-5
    assert abs((reference - removed).volume()) < 1e-5
    assert abs((stem.solid - baseline.stem.stem()).volume()) < 1e-5
    assert len(removed.decompose()) == 2
    for mark, sign in ((logo, 1), (size, -1)):
        assert badge.boundary.distance(mark) > 1.8
        x, y = mark.representative_point().coords[0]
        hit = stem.solid.ray_cast((x, y, g.SIDE + sign * 5), (x, y, g.SIDE))[0]
        assert np.isclose(hit.position[2], g.SIDE + sign * 2.6)
    assert (g.paint() - removed).volume() < 1e-5
    assert np.isclose(g.paint().volume() / removed.volume(), 0.08 / 0.6)
    print(
        "WC on trigger lettering side, upright rear 2 with loop up. Both cuts 0.60 mm."
    )


def check():
    check_parts()
    check_marks()
    support.check()
    original.axles.check(head=kit.head)
    original.joint.check_assembly(kit=kit)
    original.motion(kit=kit)
    original.wires.check(gold=kit)


if __name__ == "__main__":
    check()
