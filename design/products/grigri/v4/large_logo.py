"""Larger front inlay for the 0.4 mm A1. Rear artwork and cover stay unchanged."""

from functools import lru_cache

import shapely as sh
from shapely import Point, Polygon, box
from shapely.affinity import rotate, scale, translate

from .. import grooved, markings
from .. import model as base_model

SCALE, ANGLE, X, Y = 1.08, 98.8, 19.075, 44.54


@lru_cache(None)
def art(s=SCALE, angle=ANGLE, x=X, y=Y, stroke=0.42):
    # Original drawing grid. Open both bowls, the R leg, E and the ends of the oval.
    p = box(13.5, 0, 22, 48) | box(13.5, 25.0, 31, 48) | Point(31, 36.5).buffer(11.5)
    p -= box(22, 32.1, 29.7, 40.9) | Point(29.7, 36.5).buffer(4.4)
    r = (
        box(38.8, 11, 47.5, 48)
        | box(38.8, 25, 60.5, 48)
        | Point(60.5, 36.5).buffer(11.5)
    )
    r -= box(47.5, 32.1, 56.8, 40.9) | Point(56.8, 36.5).buffer(4.4)
    r |= Polygon([(47.5, 26), (57.7, 26), (64.8, 11), (55.2, 11)])
    e = box(70.6, 11, 80, 48) | box(72, 11, 91.8, 19.25) | box(72, 25.8, 90, 33.2)
    top = box(70.6, 39.6, 148.25, 48)
    t = box(99.2, 11, 108.7, 45)
    z = Polygon(
        [
            (128, 40),
            (141, 40),
            (125.7, 19.5),
            (143, 19.5),
            (143, 11),
            (115.1, 11),
            (115.1, 19.5),
        ]
    )
    ell = box(139.25, 11, 148.25, 48) | box(139.25, 11, 168, 19.5)
    word = sh.union_all([p, r, e, top, t, z, ell]).buffer(-1.05).buffer(1.05)
    word |= box(13.5, 45, 15.4, 50.25) | box(146.35, 45, 148.25, 50.25)
    frame = box(28, 28, 134, 31).buffer(27)

    def mm(g):
        return scale(
            translate(g, -84.5, -29), 10.8 / 138 * s, 5.28 / 58 * s, origin=(0, 0)
        )

    outer = mm(frame)
    badge = mm(word) | (outer - outer.buffer(-stroke))
    # Round the two tapering white slots into printable filament-width ends.
    windows = sorted((Polygon(h) for h in badge.interiors), key=lambda h: h.centroid.x)
    for slit in (windows[0], windows[-1]):
        rounded = slit.buffer(-0.25).buffer(0.25)
        assert not rounded.is_empty
        badge = (badge | slit) - rounded
    return markings._clean(translate(rotate(badge, angle, origin=(0, 0)), x, y))


@lru_cache(None)
def letters():
    """The printed inlay and the cam pocket use one shared outline."""
    shape = art()
    assert shape.geom_type == "Polygon" and len(shape.interiors) == 7
    return base_model.Part(
        "06 PRETZL",
        base_model.slab(shape, grooved.FRONT - 0.6, grooved.FRONT),
        "#141414",
        "rotor",
        24,
    )


def check():
    """Exercise the actual cover, including its sloping rim, with the cam at rest."""
    import numpy as np

    from design.core.geometry import mesh_of

    from .. import formed
    from . import model as m

    shell, fill = m.kit()[5], letters()
    # Compare against the original flush badge. The combined casting must
    # not change when the white/black material boundary moves.
    base = m.cam(badge=markings.pretzl()) + grooved.letters().body
    combined = shell.body + fill.body
    mesh_of(shell.body)
    mesh_of(fill.body)
    mesh_of(combined)
    assert (shell.body ^ fill.body).volume() < 1e-5
    assert (combined - base).volume() < 1e-5 and (base - combined).volume() < 1e-5
    shape = art()
    assert formed.WINDOW.contains(shape)
    assert min(Polygon(h).area for h in shape.interiors) > 0.65
    assert shape.distance(Point(m.C)) - 6.8 > 1.9
    # Project the outline from the inlay through the full thickness of cover 08.
    z = grooved.FRONT
    for yaw, pitch, required in [
        (0, 0, 0.55),
        (5, 3, 0.40),
        (16, 9, 0.06),
        (-5, -3, 0.15),
    ]:
        dx = np.tan(np.radians(yaw))
        dy = -np.tan(np.radians(pitch)) / np.cos(np.radians(yaw))
        sight = m.slab(shape, z, 45).transform(
            [[1, 0, dx, -z * dx], [0, 1, dy, -z * dy], [0, 0, 1, 0]]
        )
        margin = m.kit()[7].body.min_gap(sight, 3)
        assert margin > required, (yaw, pitch, margin)
        print(f"Window clearance at {yaw}° / {pitch}° is {margin:.3f} mm.")


if __name__ == "__main__":
    check()
