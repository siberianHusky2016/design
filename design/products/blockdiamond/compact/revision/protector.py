"""Captive B4 Blue .3 guard and removable first-layer ties. Dimensions in mm.

Two opposed fingers on each dock enter windows in a rigid cuff, clear of
the working turns. Each cuff projects into its dock. +Z is the flat printing
face of the guard in assembly coordinates.
"""

from functools import lru_cache

import numpy as np
import shapely as sh
from shapely import affinity

from design.core.geometry import prism

from ... import model as m
from ...fit import cam as stem
from ...fit import cover

# Direction from a mating face toward the other end of the sleeve in world Y.
GUIDE, TRIGGER = -1, 1
FACE = {GUIDE: stem.TOP, TRIGGER: stem.BAR}
WIDTH = 3.00
ROOT = -6.20
EXTENSION = 1.20
REACH = 0.45
WINDOW = 1.20
WINDOW_Z = 3.80
RADIUS = 0.24
LAND = 5.23
OUTSIDE = 6.20
TIP = 4.58
RAIL_HEIGHT = 0.20
TAB = 1.20


def place(solid, end, side):
    """Map a sketch in outward radius, distance from cuff and width to assembly."""
    return m.reflect(m.reflect(solid, 0, side), 1, end).translate((0, -FACE[end], 0))


@lru_cache(None)
def receiver(end, side, extra=0.0):
    """Rounded window cutter in the installed part, at the released position."""
    # The shoulder is over a millimetre behind the leading edge. Its
    # opposite lip closes before even the shortest helical slit begins.
    outline = m.rr(WINDOW_Z + 2 * extra, WINDOW + 2 * extra, RADIUS + extra)
    tool = prism(outline, 3.0, 3.0).rotate((0, 90, 0)).translate((0, REACH, 0))
    return place(tool, end, side)


@lru_cache(None)
def finger(end, side):
    reach = REACH
    # The entry ramp spreads the finger. A short flat face behind the tooth
    # bears against the cuff. Leave both edges of the working turn free.
    # The trigger prints upright. Split its shoulder over consecutive
    # 0.10 mm layers, with a flat 0.18 mm retaining lip at the nose.
    shoulder = (
        [(TIP, -0.291), (4.76, -0.291), (4.97, -0.323), (LAND, -0.583)]
        if end == TRIGGER
        else [(TIP, -0.30), (4.98, -0.30), (LAND, -0.55)]
    )
    outline = sh.Polygon(
        [
            (LAND, ROOT - 0.35),
            (5.68, ROOT - 0.35),
            (OUTSIDE, ROOT + 0.30),
            (OUTSIDE, reach + 0.39),
            (OUTSIDE - 0.25, reach + 0.64),
            (5.43, reach + 0.64),
            (TIP, reach - 0.02),
            *((x, reach + y) for x, y in shoulder),
        ]
    )
    return prism(outline, WIDTH, -WIDTH / 2)


@lru_cache(None)
def socket(end):
    """Clear the sides and back of each cantilever, leaving the floor intact."""
    if end == GUIDE:
        # The new guide is fused to the rail. No sliding bore, counterbore,
        # cross pin or loose insert. Keep all four original cable funnels.
        seat = cover.outline(1.10) - cover.outline(0.25)
        body = stem.guide_blank() + m.rail(seat, stem.TOP - 0.08, stem.TOP + 1.2)
        body -= stem.guide_channels()
    else:
        body = stem.trigger()
    # Deepen only the annular seat. The central cable outlets, wire
    # flares and the trigger's slide remain at their original stations.
    center = affinity.scale(cover.aperture().buffer(-0.25), yfact=-1, origin=(0, 0))
    groove = m.rail(cover.outline(0.25) - center, -0.10, EXTENSION)
    body -= place(groove, end, 1)
    cut = prism(sh.box(4.28, ROOT, 8.0, 1.6), WIDTH + 1.4, -WIDTH / 2 - 0.7)
    for side in m.SIDES:
        body -= place(cut, end, side)
    return body


@lru_cache(None)
def attach(end):
    body = socket(end)
    for side in m.SIDES:
        body += place(finger(end, side), end, side)
    return body


def guide():
    return attach(GUIDE)


def trigger():
    return attach(TRIGGER)


@lru_cache(None)
def _rest():
    # The original ribs and all eight slots remain intact. Both
    # extensions have the same continuous section as their cuff.
    rim = cover.body_section().extrude(EXTENSION + 0.05)
    guard = (
        cover.sleeve()
        + rim.translate((0, 0, -EXTENSION))
        + rim.translate((0, 0, cover.FREE - 0.05))
    )
    guard = guard.rotate((-90, 0, 0)).translate((0, -stem.BAR, 0))
    for end in (GUIDE, TRIGGER):
        for side in m.SIDES:
            guard -= receiver(end, side)
    return guard


def offset_factors(points):
    """Fraction of trigger travel in world coordinates, rigid at each cuff."""
    x, y, z = np.asarray(points).T
    return 1 - cover.offset_factors(np.c_[x, -z, y + stem.BAR])


def sleeve(travel=0.0):
    if abs(travel) < 1.0e-7:
        return _rest()

    def extend(points):
        points[:, 1] -= travel * offset_factors(points)
        return points

    return _rest().warp_batch(extend)


@lru_cache(None)
def bare_bed():
    """Print the bore along X. The flattened cuff edge rests on the bed."""
    return sleeve().transform(
        [[0, 1, 0, stem.BAR - cover.FREE / 2], [1, 0, 0, 0], [0, 0, -1, cover.BED_FLAT]]
    )


@lru_cache(None)
def runners():
    """Locate each sacrificial tie on the actual contact region of its turn."""
    bands = bare_bed().slice(RAIL_HEIGHT / 2).to_polygons()
    assert len(bands) == cover.TURNS + 1
    half = cover.FREE / 2 + EXTENSION + 0.55
    rail = sh.box(-half, 4.45, half, 8.45).buffer(0.55, quad_segs=8)
    pads = []
    for side in m.SIDES:
        pads.append(affinity.scale(rail, yfact=side, origin=(0, 0)))
        line = sh.LineString([(-20, 2.92 * side), (20, 2.92 * side)])
        for band in bands:
            edge = sh.Polygon(band) & line
            x = np.clip(edge.centroid.x, -14.28 - EXTENSION / 2, 14.10 + EXTENSION / 2)
            assert edge.bounds[0] < x - TAB / 2 < x + TAB / 2 < edge.bounds[2]
            tab = sh.box(x - TAB / 2, 2.18, x + TAB / 2, 4.65)
            pads.append(affinity.scale(tab, yfact=side, origin=(0, 0)))
    return sh.union_all(pads)


@lru_cache(None)
def bed():
    """One connected 0.20 mm base. Clip the two rows of tabs after cooling."""
    return bare_bed() + prism(runners(), RAIL_HEIGHT)


def settings():
    """Overrides for the dedicated A1 PETG plate, based on the recovery trial."""
    return {
        "wall_loops": 4,
        "seam_position": "aligned",
        "bottom_shell_layers": 8,
        "top_shell_layers": 8,
        "sparse_infill_pattern": "rectilinear",
        "initial_layer_speed": 10,
        "initial_layer_infill_speed": 12,
        "default_acceleration": 650,
        "initial_layer_acceleration": 250,
        "initial_layer_travel_acceleration": 750,
        "inner_wall_acceleration": 600,
        "outer_wall_acceleration": 400,
        "top_surface_acceleration": 400,
        "travel_acceleration": 900,
        "travel_speed": 110,
        "outer_wall_speed": 22,
        "inner_wall_speed": 28,
        "gap_infill_speed": 25,
        "top_surface_speed": 25,
        "internal_solid_infill_speed": 28,
        "bridge_speed": 18,
        "overhang_1_4_speed": 20,
        "overhang_2_4_speed": 18,
        "overhang_3_4_speed": 15,
        "overhang_4_4_speed": 10,
        "overhang_totally_speed": 10,
        "reduce_crossing_wall": 1,
        "brim_type": "no_brim",
        "brim_width": 0,
        "elefant_foot_compensation": 0.065,
        "enable_support": 0,
    }
