"""Study 07 changes only the thumb rest and the two integral axle shields."""

from functools import lru_cache

from shapely import affinity
from shapely.geometry import Polygon

from design.core.geometry import prism

from .. import model as m
from ..direct import grip
from ..rings import head
from ..sculpt import trim as prior

BACK_MARK = 121.10
BASE_Y = -4.80
TIP_Y = -29.60
HALF_BASE = 17.70
RADIUS = 3.10


def back_badge():
    """Slightly smaller than the guide mark to fit in the triangular frame."""
    return affinity.scale(prior.badge(), xfact=0.88, yfact=0.88, origin=(0, 0))


def rear_rim():
    # Print the outline flat. A recessed field would bridge the complete panel.
    outer = m.fillet(Polygon([(0, 10.20), (-8.70, -4.15), (8.70, -4.15)]), 1.75)
    return outer - outer.buffer(-0.90)


def rear_shape(poly, x, depth):
    return prism(poly, depth, x).rotate((0, -90, 0)).translate((0, -BACK_MARK, 0))


def reverse(depth):
    return rear_shape(back_badge(), 5.15, depth)


def pin_paint():
    """An optional paint mark on the existing flat rear pin. No change to the pin."""
    from ..sculpt import cam

    return (
        prism(
            affinity.scale(prior.badge(), xfact=0.58, yfact=0.58, origin=(0, 0)),
            0.065,
            grip.PIN_HEAD,
        )
        .rotate((0, -90, 0))
        .translate((0, -cam.ANCHOR, 0))
    )


@lru_cache(None)
def thumb():
    return grip.thumb() - reverse(1.20) - rear_shape(rear_rim(), 5.35, 1.0)


@lru_cache(None)
def triangle():
    """A true isosceles construction with the same radius on all three corners."""
    return m.fillet(
        Polygon([(-HALF_BASE, BASE_Y), (HALF_BASE, BASE_Y), (0, TIP_Y)]), RADIUS
    )


def crown():
    return m.bar([(-m.HALF, 0), (m.HALF, 0)], 5.90)


@lru_cache(None)
def shield():
    # The triangle base overlaps the bearing bar by 1.10 mm.
    return crown() | triangle()


@lru_cache(None)
def cap(nut):
    """Build both external profiles from one centered outline, with no legacy arm."""
    height = m.HEAD_SEAT - head.CAP + (4.15 if nut else 3.10)
    plate = prism(shield(), 1.40)
    for i in range(1, 5):
        plate += prism(shield().buffer(-0.20 * i), 0.22, 1.39 + (i - 1) * 0.20)
    g = plate + prism(crown(), height)
    return m.main_holes(g) - prior.pockets(nut)


def caps():
    return {
        "11_head_cap": m.Part(cap(False), 1, "black"),
        "12_nut_cap": m.Part(cap(True), 1, "black"),
    }
