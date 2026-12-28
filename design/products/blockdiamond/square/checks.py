"""Study 09 assembly checks. Compare the two cuff seats against Study 08."""

import json
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from hashlib import sha256
from itertools import product

import numpy as np
import trimesh as tm
from shapely.geometry import Polygon

from .. import assembly as a
from .. import model as m
from ..bars import cam as old
from ..direct.checks import wire_hits
from ..rings import head
from ..sculpt import cam as drive
from ..sculpt.checks import straightening, taut
from . import cam

# In a transverse cut the guide overlaps the top 1.35 mm of the sleeve,
# and the trigger overlaps the lower 1.20 mm. All stations are in mm.
SEATS = (("03_fairlead", 1.35, -1), ("05_trigger", 1.20, 1))
CASES = [(0.0, 0.0), *product((-head.PLAY, head.PLAY), repeat=2)]


def compare_exports(out):
    """Inspect actual 3D exports and unchanged STL inputs, including paint and wires."""
    siblings = []
    for key in old.designs():
        [ref] = list((old.OUT / "stl").glob(f"{key}_*.stl"))
        new = out / "stl" / ref.name
        assert sha256(new.read_bytes()).digest() == sha256(ref.read_bytes()).digest(), (
            key
        )
        siblings.append(ref.name)
    assert len(siblings) == 12
    counts = {}
    digests = {}
    for pose in ("open.glb", "closed.glb"):
        baseline, update = [
            tm.load_scene(root / pose, process=False) for root in [old.OUT, out]
        ]
        assert set(baseline.graph.nodes_geometry) == set(update.graph.nodes_geometry)
        assert len(update.graph.nodes_geometry) == 47
        changed = []
        for name in baseline.graph.nodes_geometry:
            a0, ref = baseline.graph.get(name)
            a1, part = update.graph.get(name)
            assert ref == part and np.array_equal(a0, a1), name
            x = baseline.geometry[ref]
            y = update.geometry[part]
            assert np.array_equal(
                x.visual.material.baseColorFactor, y.visual.material.baseColorFactor
            ), name
            if not np.array_equal(x.vertices, y.vertices) or not np.array_equal(
                x.faces, y.faces
            ):
                changed.append(name)
        assert len(changed) == 1 and changed[0].startswith("13_sleeve_"), changed
        counts[pose] = len(update.graph.nodes_geometry) - 1
        digests[pose] = sha256((out / pose).read_bytes()).hexdigest()
        # The file stores float32 coordinates in metres. Very short edges
        # can collapse on export even if the double-precision CAD is valid.
        sleeve = update.geometry[update.graph.get(changed[0])[1]]
        assert sleeve.is_volume and sleeve.body_count == 1
        assert np.all(sleeve.area_faces > 0.0), (
            pose,
            int((sleeve.area_faces == 0.0).sum()),
        )
    return {
        "unchanged_stl_files": siblings,
        "unchanged_scene_nodes": counts,
        "glb_sha256": digests,
    }


@lru_cache(maxsize=1)
def original_cuff():
    from ..sculpt import cover as round_cover

    return sorted(
        (Polygon(q) for q in round_cover.sleeve().slice(0.4).to_polygons()),
        key=lambda p: p.area,
    )


def seating(parts, travel):
    """Check actual seated depth, landing area, and radial clearance to both pockets."""
    # Turn the part about X so that +Z is the original +Y stem axis.
    objects = {
        p.label: p.geom.rotate((90, 0, 0))
        for p in parts
        if p.label in ("13_sleeve", "03_fairlead", "05_trigger")
    }
    sleeve = objects["13_sleeve"]
    bounds = sleeve.bounding_box()
    assert (
        abs(bounds[2] + drive.BAR + travel) < 1.0e-5
        and abs(bounds[5] + drive.TOP) < 1.0e-5
    )
    rows = []
    for name, depth, sign in SEATS:
        socket = objects[name]
        face = -drive.TOP if sign < 0 else -drive.BAR - travel
        # Opposing cuts 20 microns inside each mating face avoid coplanar
        # facet decisions. Subtract the guide/trigger openings from the land.
        land = socket.slice(face - sign * 0.02)
        end = sleeve.slice(face + sign * 0.02)
        overlap = (land ^ end).area()
        assert overlap > 0.99 * end.area() and overlap > 73.0, (
            name,
            overlap,
            end.area(),
        )
        gaps = []
        errors = []
        for z in face + sign * np.linspace(0.02, depth - 0.02, 5):
            wall = socket.slice(z)
            cuff = sleeve.slice(z)
            assert len(wall.to_polygons()) == len(cuff.to_polygons()) == 2
            assert (wall ^ cuff).area() < 1.0e-6
            rim = min(wall.to_polygons(), key=lambda p: Polygon(p).area)
            polygons = sorted(
                (Polygon(q) for q in cuff.to_polygons()), key=lambda p: p.area
            )
            outside = polygons[-1]
            errors.append(
                [
                    new.hausdorff_distance(ref)
                    for new, ref in zip(polygons, original_cuff(), strict=True)
                ]
            )
            assert Polygon(rim).contains(outside)
            gaps.append(Polygon(rim).boundary.distance(outside.boundary))
        assert min(gaps) > 0.20, (name, gaps)
        rows.append([overlap, min(gaps), *np.max(errors, axis=0)])
    return rows


def sample(i):
    """Check lobe end play, loose and straight wire approaches and isolated lobe movement."""
    t = i / m.SWEEP
    travel = drive.travel(t)
    for play in CASES:
        parts, paths = cam.build(t, play)
        bad = a.overlaps(parts)
        assert not bad, (i, play, bad)
        wire_hits(parts, paths)
        wire_hits(parts, {key: taut(line) for key, line in paths.items()})
        if play == (0.0, 0.0):
            seats = seating(parts, travel)
    state = old.head_parts(t)
    for parked in (0.0, 1.0):
        others = old.head_parts(parked)
        single = [
            p if (p.side, p.sign) == (1, 1) else q
            for p, q in zip(state, others, strict=True)
        ]
        assert not a.overlaps([a.Item("bridge", drive.bridge(), m.WHITE), *single])
    return travel, seats


def run():
    exports = compare_exports(cam.OUT)
    reference = np.array(seating(old.build(0.0)[0], 0.0))
    samples = range(int(m.SWEEP) + 1)
    with ProcessPoolExecutor(5) as pool:
        states = list(pool.map(sample, samples))
    travel = np.array([s[0] for s in states])
    assert np.all(np.diff(travel) > 0)
    measurements = np.array([s[1] for s in states])
    seats = {}
    for j, (name, depth, _) in enumerate(SEATS):
        overlap, gap, bore_error, outer_error = measurements[:, j].T
        assert outer_error.max() < 0.005, (name, outer_error.max())
        assert bore_error.max() < 0.005, (name, bore_error.max())
        # Compare to the original circular cuffs. This tests the actual
        # carrying faces, rather than treating the entire land as bonded.
        assert np.max(np.abs(overlap - reference[j, 0])) < 0.25, (
            name,
            overlap,
            reference,
        )
        assert np.min(gap) > reference[j, 1] - 0.015, (name, gap, reference)
        seats[name] = {
            "socket_depth_mm": depth,
            "max_outer_profile_change_mm": round(float(outer_error.max()), 7),
            "max_bore_profile_change_mm": round(float(bore_error.max()), 7),
            "sampled_radial_clearance_mm": round(float(gap.min()), 5),
            "study_08_radial_clearance_mm": round(float(reference[j, 1]), 5),
            "projected_contact_mm2": round(float(overlap.min()), 5),
            "study_08_projected_contact_mm2": round(float(reference[j, 0]), 5),
        }
    results = {
        "scope": "Nominal CAD with prescribed movement. No physical test of adhesion, spring stiffness, fatigue, wire drag or ring retention.",
        "changed_part_numbers": [13],
        **exports,
        "cuff_seats": seats,
        "axial_sections_per_seat_and_pose": 5,
        "seat_poses": len(states),
        "assembly_poses": len(CASES) * len(states),
        "additional_straight_wire_poses": len(CASES) * len(states),
        "additional_single_lobe_poses": 2 * len(states),
        "stroke_mm": round(travel[-1], 5),
        "straight_wire_stroke_mm": round(
            travel[-1] - straightening(0.0) + straightening(1.0), 5
        ),
    }
    (cam.OUT / "checks.json").write_text(json.dumps(results, indent=2) + "\n")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    run()
