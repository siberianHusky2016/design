"""Inspect deposited PETG envelopes for the B4 double-ended snap axles."""

import numpy as np
import shapely as sh

from ..rings.plates import Paths
from . import stack


def _footprint(q):
    """Treat the commanded widths as round-ended 2-D beads."""
    return sh.union_all(
        sh.buffer(sh.linestrings(q[:, :4].reshape(-1, 2, 2)), q[:, 4] / 2)
    )


def _bed(p, a, rod):
    first, second = np.unique(p.z[p.model])[:2]
    contact = _footprint(p.q[p.layer(first)])
    brim = _footprint(p.q[~p.model & ~p.support])
    assert abs(first - 0.20) < 0.001 and contact.area > 0 and not brim.is_empty
    result = {
        "first_layer_islands": len(sh.get_parts(contact)),
        "contact_mm2": round(contact.area, 3),
        "model_to_brim_gap_mm": round(contact.distance(brim), 4),
        "first_layer_over_brim_mm2": round(contact.intersection(brim).area, 3),
        "second_layer_over_brim_mm2": round(
            _footprint(p.q[p.layer(second)]).intersection(brim).area, 3
        ),
    }
    if rod:
        # The axial root of the slit is rounded. Start the gauge at the
        # straight section. Report each end separately, without the model.
        result["brim_in_open_split_mm2"] = [
            round(
                brim.intersection(
                    sh.box(-a.SPLIT / 2, a.ROOT, a.SPLIT / 2, a.END)
                    if side == -1
                    else sh.box(-a.SPLIT / 2, -a.END, a.SPLIT / 2, -a.ROOT)
                ).area,
                4,
            )
            for side in (-1, 1)
        ]
    return result


def _plate(p, a):
    """Measure all four throat flats, the arc spacing and the retaining ledges."""
    levels = np.unique(p.z[p.model])
    result = []
    for x in (-stack.HALF, stack.HALF):
        dist = p.distances(x, 0)
        floor = max(p.z[p.model & (dist < (a.THROAT_R + a.WELL / 2) / 2)])
        assert abs(floor - a.FLOOR) < 0.06
        lower = p.model & (p.z <= floor) & (dist < 2.8)
        ring = p.model & (p.z > floor)
        well = 2 * dist[ring].min()
        assert well > a.R * 2
        seat = p.q[lower].copy()
        seat[:, [0, 2]] -= x
        area = _footprint(seat)
        # At the center of the hole, use the complete stack of throat layers.
        extents = []
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            hit = area.intersection(sh.LineString([(0, 0), (dx * 2, dy * 2)]))
            extents.append(hit.distance(sh.Point(0, 0)))
        assert np.isfinite(extents).all() and min(extents) > a.NECK_HALF
        # Use the last throat layer separately: it is the bearing surface.
        lip = seat[seat[:, 5] == floor]
        ledge = _footprint(lip)
        ledges = [
            ledge.intersection(sh.LineString([(0, 0), (2 * side, 0)])).distance(
                sh.Point(0, 0)
            )
            for side in (-1, 1)
        ]
        assert max(ledges) < a.R
        result.append(
            (
                area,
                {
                    "flat_opening_mm": round(sum(extents[:2]), 4),
                    "arc_opening_mm": round(sum(extents[2:]), 4),
                    "max_ledge_half_opening_mm": round(max(ledges), 4),
                    "floor_height_mm": round(float(floor), 4),
                    "min_well_diameter_mm": round(float(well), 4),
                    "well_depth_mm": round(float(levels[-1] - floor), 4),
                },
            )
        )
    return result


def _tip(p, side, a):
    """Project each prong through the cap with the same deflection as the CAD test."""
    # The bed Y coordinate is the negative of the installed axial coordinate.
    q = p.q[p.model].copy()
    q[:, [1, 3]] *= -side
    neck = (a.SHAFT_END + a.SHOULDER) / 2
    land = a.SHOULDER + a.LAND / 2
    central = []
    thickness = []
    pressed = []
    slit, compressed = np.inf, np.inf
    nose = 0.0
    shoulder = np.inf
    low = 0.0
    for z in np.unique(q[:, 5]):
        layer = q[(q[:, 5] == z) & (np.maximum(q[:, 1], q[:, 3]) > a.ROOT - 1)]
        end = _footprint(layer).intersection(sh.box(-3, a.ROOT + 0.1, 3, a.END + 1))
        if end.is_empty:
            low = z
            continue
        assert not end.intersects(sh.LineString([(0, a.ROOT + 0.1), (0, a.END + 1)]))
        nose = max(nose, end.bounds[3])
        # Include the point where a long, straight pass first enters the cap.
        points = sh.get_coordinates(
            end.intersection(sh.box(-3, stack.CAP, 3, a.END + 1))
        )
        pts = np.vstack((sh.get_coordinates(end), points))
        # Shift the longitudinal sections along X. Flexion does not change
        # the layer heights in this model. Each prong spans the full layer.
        x = pts[:, 0]
        u = pts[:, 1]
        flex = a.bend(np.c_[x, np.zeros_like(x), u], a.SQUEEZE)[:, 0]
        slit = min(slit, 2 * min(abs(x)))
        compressed = min(compressed, 2 * min(np.sign(x) * flex))
        for sign in (-1, 1):
            at_tip = (x * sign > 0) & (u >= stack.CAP)
            if at_tip.any():
                pressed.append(
                    sh.box(
                        min(flex[at_tip]), low - a.FLAT, max(flex[at_tip]), z - a.FLAT
                    )
                )
        # A single wall at the crown does not describe the mid-plane neck.
        # Report the mid-plane passes and the smallest actual pass count.
        cut = (layer[:, 1] > neck) != (layer[:, 3] > neck)
        lines = layer[cut]
        if len(lines):
            x0, y0, x1, y1 = lines[:, :4].T
            centers = x0 + (x1 - x0) * (neck - y0) / (y1 - y0)
            counts = [np.count_nonzero(centers * sign > 0) for sign in (-1, 1)]
            spans = end.intersection(sh.LineString([(-3, neck), (3, neck)]))
            widths = [part.length for part in sh.get_parts(spans) if part.length > 0.01]
            assert min(counts) > 0 and len(widths) == 2
            thickness.append((min(counts), min(widths)))
            if abs((low + z) / 2 - a.FLAT) <= 0.35:
                land_cut = end.intersection(sh.LineString([(-3, land), (3, land)]))
                extents = (-land_cut.bounds[0], land_cut.bounds[2])
                # Axial length of material that extends at least half the
                # nominal overlap past the throat on each side.
                reach = (a.R + a.THROAT) / 2
                spans = [
                    end.intersection(
                        sh.LineString([(sx * reach, neck), (sx * reach, a.END)])
                    ).length
                    for sx in (-1, 1)
                ]
                for sx in (-1, 1):
                    edge = end.intersection(
                        sh.LineString([(sx * a.THROAT, neck), (sx * a.THROAT, a.END)])
                    )
                    assert not edge.is_empty
                    shoulder = min(shoulder, edge.bounds[1])
                central.append((min(counts), min(widths), min(extents), min(spans)))
        low = z
    assert slit > 0 and compressed > 0 and len(central) >= 4
    passes, width, radius, length = np.min(central, axis=0)
    assert radius > a.THROAT and length > a.LAND / 2
    return sh.union_all(pressed), {
        "end": int(side),
        "nose_from_center_mm": round(nose, 4),
        "min_midplane_shoulder_from_center_mm": round(shoulder, 4),
        "minimum_open_split_mm": round(float(slit), 4),
        "minimum_squeezed_split_mm": round(float(compressed), 4),
        "neck_min_passes": int(min(thickness)[0]),
        "neck_min_span_mm": round(float(min(w for _, w in thickness)), 4),
        "midplane_layers": len(central),
        "midplane_neck_min_passes": int(passes),
        "midplane_neck_min_span_mm": round(float(width), 4),
        "midplane_hook_min_reach_mm": round(float(radius), 4),
        "midplane_hook_min_axial_span_mm": round(float(length), 4),
    }


def inspect(job, rows):
    """Read the matching constants at call time to avoid a circular import."""
    from . import print_axle as a

    plates, ends, first, notes = [], [], {}, []
    for obj in job["objects"]:
        n = int(obj["stl"][:2])
        if n not in (24, 25):
            continue
        x, y = obj["center"]
        width, length = (a.R, a.END) if n == 24 else (stack.HALF + a.BOSS, a.BOSS)
        local = Paths(
            [
                (h, k, w, (i - x, j - y), (u - x, v - y), e)
                for h, k, w, (i, j), (u, v), e in rows
                if abs(i - x) < width + 4 and abs(j - y) < length + 4
            ]
        )
        bed = _bed(local, a, n == 24)
        first[obj["object"]] = bed
        if bed["first_layer_islands"] != 1:
            notes.append(
                f"{obj['object']} has separate first-layer regions. Check adhesion."
            )
        if n == 24:
            for side in (-1, 1):
                profile, tip = _tip(local, side, a)
                ends.append((profile, {"object": obj["object"], **tip}))
        else:
            plates.extend(_plate(local, a))
    assert len(plates) == len(ends) == 4
    for profile, tip in ends:
        tip["minimum_throat_gap_squeezed_mm"] = round(
            min(profile.distance(area) for area, _ in plates), 4
        )
        tip["minimum_hook_overlap_at_midplane_mm"] = round(
            tip["midplane_hook_min_reach_mm"]
            - max(ob["max_ledge_half_opening_mm"] for _, ob in plates),
            4,
        )
        tip["midplane_shoulder_past_ledge_mm"] = round(
            tip["min_midplane_shoulder_from_center_mm"]
            - stack.CAP
            - max(b["floor_height_mm"] for _, b in plates),
            4,
        )
        tip["seated_nose_recess_mm"] = round(
            stack.CAP
            + min(b["floor_height_mm"] + b["well_depth_mm"] for _, b in plates)
            - tip["nose_from_center_mm"],
            4,
        )
        assert (
            tip["midplane_shoulder_past_ledge_mm"] > 0
            and tip["seated_nose_recess_mm"] > 0
            and tip["minimum_throat_gap_squeezed_mm"] > 0
            and tip["minimum_hook_overlap_at_midplane_mm"] > 0
        ), tip
    if any(b["model_to_brim_gap_mm"] > 0.01 for b in first.values()):
        notes.append(
            "The first layer has some clearance to the brim. Check for lift on both axles."
        )
    if any(max(b.get("brim_in_open_split_mm2", [0])) > 0.01 for b in first.values()):
        notes.append(
            "Remove brim material inside the splits before pressing the plates on."
        )
    if any(b["second_layer_over_brim_mm2"] > 0.1 for b in first.values()):
        notes.append(
            "Layer two extends above the brim. Let the plate cool and trim the fringe without cutting the hooks."
        )
    if any(t["neck_min_passes"] == 1 for _, t in ends):
        notes.append(
            "One pass at some neck heights. Check each thin tip before flexing."
        )
    return {
        "bed": first,
        "tips": [t for _, t in ends],
        "bores": [b for _, b in plates],
        "notes": notes,
        "scope": "Nominal bead-width projections and sampled CAD deflection. No sag, shrinkage, adhesion, retention force or strength model.",
    }
