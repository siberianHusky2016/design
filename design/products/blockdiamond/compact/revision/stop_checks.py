"""Check the B4 thumb-loop stop against the grip, both crimps and four leads.

Run after building the grip plate with the CAD environment active.

    python -m design.products.blockdiamond.compact.revision.stop_checks

Use --cad-only to omit the projected A1 toolpath check.
"""

import argparse
import json
from hashlib import sha256

import numpy as np
import shapely as sh
from shapely import affinity

from design.components.hardware import wire
from design.core.validation import sweep_wire

from ...fit import cam as stem
from . import body, checks, head, model, protector
from .specs import BLUE, STROKE

TRIGGER_PLAY = 0.30  # radial allowance in stem.trigger()
TUBE_FLOAT = (2.90 - wire.ENVELOPE[0]) / 2  # each side of the formed tube in its seat
PROBE = 0.10
SECTION = 0.00001


def offsets(radius):
    if not radius:
        return [(0.0, 0.0)]
    angles = np.deg2rad(np.arange(0, 360, 10))
    return np.c_[np.cos(angles), np.sin(angles)] * radius


def section(solid, station):
    """Use X and Z on the two mating faces, at the given distance below the axles."""
    paths = solid.rotate((-90, 0, 0)).slice(station).to_polygons()
    return sh.symmetric_difference_all([sh.Polygon(p) for p in paths])


def footprint(nose, underside, dx, dz):
    contact = nose & affinity.translate(underside, xoff=dx, yoff=dz)
    # Count the two side lands separately. The ends of the hole cannot
    # conceal a missing side land. Report the complete footprint as well.
    edge = stem.slide(TRIGGER_PLAY).bounds[2]
    left = contact & sh.box(-10, -10, -edge, 10)
    right = contact & sh.box(edge, -10, 10, 10)
    assert min(left.area, right.area) > 1, (dx, dz, left.area, right.area)
    return contact.area, left.area, right.area


def cad(spec=BLUE):
    stroke = head.travel(1.0, spec=spec)
    assert np.isclose(stroke, STROKE, atol=1e-6, rtol=0)
    stop = body.CONTACT
    assert np.isclose(stop, stem.BASE + stroke, rtol=0, atol=1e-6)
    trigger = protector.trigger().translate((0, -stroke, 0))
    loop = body.loop()
    assert np.isclose(trigger.bounding_box()[1], -stop, atol=1e-6)
    assert np.isclose(loop.bounding_box()[4], -stop, atol=1e-6)
    guard = protector.sleeve(stroke).bounding_box()
    assert np.isclose(
        guard[4] - guard[1], stem.GUARD + stroke + 2 * protector.EXTENSION
    )
    # Only the last 6 mm near the stop can contact the tube or wire tails.
    # The opposite cut face is more than 4 mm from those envelopes.
    nose = loop.trim_by_plane((0, 1, 0), -(stop + 6))
    grip = trigger.trim_by_plane((0, -1, 0), stop - 6)
    bottom = section(grip, stop - SECTION)
    top = section(nose, stop + SECTION)
    items, lines = head.build(1.0, spec=spec)
    crimps = [item.geom for item in items if item.label == "16_splice"]
    shifted = [
        item.geom.translate((0, 0, -item.side * TUBE_FLOAT))
        for item in items
        if item.label == "16_splice"
    ]
    assert len(shifted) == 2
    for tube in shifted:
        assert (tube ^ grip).volume() < 1e-6
    wires = [sweep_wire(line[-27:], wire.WIRE) for line in lines.values()]
    assert len(crimps) == 2 and len(wires) == 4
    rows = {}
    for key, radius in (
        ("centered", 0.0),
        ("trigger_play", TRIGGER_PLAY),
        ("opposed_fit_limits", TRIGGER_PLAY + body.FIT),
    ):
        trials = []
        for dx, dz in offsets(radius):
            area, left, right = footprint(top, bottom, dx, dz)
            # Relative motion is equivalent to translating the loop oppositely.
            moved = nose.translate((-dx, 0, -dz))
            assert (moved ^ grip).volume() < 1e-6
            assert np.isclose(moved.min_gap(grip.translate((0, PROBE, 0)), 1), PROBE)
            overlap = (moved ^ grip.translate((0, -PROBE, 0))).volume()
            assert overlap > 0.95 * area * PROBE, (dx, dz, overlap, area)
            tc = min(moved.min_gap(crimp, 4.0) for crimp in crimps)
            tw = min(moved.min_gap(lead, 4.0) for lead in wires)
            tf = min(moved.min_gap(tube, 4.0) for tube in shifted)
            assert min(tc, tw, tf) > 0.0, (dx, dz, tc, tw, tf)
            trials.append((area, left, right, overlap, tc, tw, tf))
        names = (
            "contact_mm2",
            "left_land_mm2",
            "right_land_mm2",
            "overpull_interference_mm3",
            "to_crimp_mm",
            "to_wire_mm",
            "to_crimp_shifted_inward_mm",
        )
        rows[key] = {
            "relative_offset_mm": round(radius, 4),
            "samples": len(trials),
            "minimum": dict(
                zip(names, np.min(trials, axis=0).round(4).tolist(), strict=True)
            ),
        }
    return {
        "stop_station_mm": round(stop, 4),
        "trigger_pull_mm": round(stroke, 4),
        "dock_spacing_mm": round(stem.GUARD + stroke, 4),
        "cover_tip_to_tip_mm": round(guard[4] - guard[1], 4),
        "extra_pull_probe_mm": PROBE,
        "crimp_shift_toward_stem_mm": TUBE_FLOAT,
        "checks": rows,
    }


def beads(p, mask):
    q = p.q[mask]
    paths = sh.linestrings(q[:, :4].reshape(-1, 2, 2))
    return sh.union_all(sh.buffer(paths, q[:, 4] / 2, quad_segs=12))


def sliced(output=model.OUT):
    """Project the first grip layer and corresponding upright loop-wall strips."""
    job, _ = checks.toolpaths("grip", output)
    for obj in job["objects"]:
        if int(obj["stl"][:2]) in (2, 5):
            assert (
                sha256((output / "stl" / obj["stl"]).read_bytes()).hexdigest()
                == obj["source_sha256"]
            )
    p, o, part, _ = checks.placed("grip", 5, output)
    assert part.bed == (90, 0, 0) and np.isclose(o[2], stem.BASE)
    first = p.z[p.model].min()
    lower = beads(p, p.layer(first))
    lower = affinity.translate(lower, xoff=-o[0], yoff=-o[1])
    lower = affinity.scale(lower, xfact=1, yfact=-1, origin=(0, 0))
    p, o, part, _ = checks.placed("grip", 2, output)
    assert part.bed == (0, -90, 0)
    face_y = o[1] - body.CONTACT
    line = sh.LineString([(o[0] - 8, face_y - PROBE), (o[0] + 8, face_y - PROBE)])
    pieces, advances = [], []
    # Bed axes on the loop are (-Z,Y,X). Reconstruct the projected material
    # a tenth of a millimeter behind its nominal end. The real first touch
    # may be a single bead at a seam, rather than this near-face section.
    lo = 0.0
    close = p.model & (np.max(p.q[:, [1, 3]], axis=1) > face_y - 3)
    for hi in np.unique(p.z[p.model]):
        mask = close & p.layer(hi)
        if mask.any():
            band = beads(p, mask)
            advances.append(band.bounds[3] - face_y)
            for seg in sh.get_parts(band & line):
                if seg.length > 0.001:
                    pieces.append(
                        sh.box(
                            lo - o[2],
                            o[0] - seg.bounds[2],
                            hi - o[2],
                            o[0] - seg.bounds[0],
                        )
                    )
        lo = hi
    nose = sh.union_all(pieces)
    assert len(pieces) > 10 and abs(max(advances)) < 0.20, (len(pieces), max(advances))
    # With no loop supports, an abrupt cantilever at the upper pad would
    # print in air. The relieved corner advances one layer at a time.
    step = float(max(np.diff(advances)))
    assert step < 0.30, step
    area, left, right = footprint(nose, lower, 0, 0)
    shifted = [
        footprint(nose, lower, dx, dz) for dx, dz in offsets(TRIGGER_PLAY + body.FIT)
    ]
    return {
        "section_behind_loop_end_mm": PROBE,
        "projected_area_mm2": round(area, 4),
        "side_land_areas_mm2": [round(left, 4), round(right, 4)],
        "minimum_projected_area_with_opposed_play_mm2": round(
            min(p[0] for p in shifted), 4
        ),
        "furthest_bead_toward_trigger_from_nominal_mm": round(max(advances), 4) or 0.0,
        "max_positive_end_step_mm": round(step, 4),
        "grip_gcode_sha256": job["gcode_sha256"],
    }


def run(cad_only=False):
    report = cad()
    if not cad_only:
        report["toolpaths"] = sliced()
    report["scope"] = (
        "Static geometry with the loop fully seated. The trigger and loop are parallel. "
        "The inward crimp shift is an independent envelope check, with no axial drift along the tube. "
        "Tested lateral translations omit tilt, deformation, glue, shrinkage and wire slack. "
        "The first lobe to reach its slot end can limit actual travel."
    )
    text = json.dumps(report, indent=2) + "\n"
    if not cad_only:
        (model.OUT / "stop-checks.json").write_text(text)
    print(text)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cad-only", action="store_true")
    run(parser.parse_args().cad_only)
