"""Study 08. Verify the original seats and guided motion, with the rubber exposed."""

import json
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from itertools import product

import numpy as np
import trimesh as tm
from shapely.geometry import LineString

from design.core.geometry import prism

from .. import assembly as a
from .. import model as m
from ..direct.checks import wire_hits
from ..isosceles import cam as old
from ..isosceles import trim
from ..rings import head
from ..sculpt import cam as drive
from ..sculpt.checks import straightening, taut
from . import cam


def sample(i):
    t = i / m.SWEEP
    for play in [(0.0, 0.0), *product((-head.PLAY, head.PLAY), repeat=2)]:
        parts, paths = cam.build(t, play)
        bad = a.overlaps(parts)
        assert not bad, (i, play, bad)
        wire_hits(parts, paths)
        wire_hits(parts, {k: taut(p) for k, p in paths.items()})
    state = cam.head_parts(t)
    for park in (0.0, 1.0):
        other = cam.head_parts(park)
        single = [
            p if (p.side, p.sign) == (1, 1) else q
            for p, q in zip(state, other, strict=True)
        ]
        assert not a.overlaps([a.Item("bridge", drive.bridge(), m.WHITE), *single])
    return drive.travel(t)


def run():
    report = {}
    for name in cam.designs():
        stl = next((cam.OUT / "stl").glob(name + "_*.stl"))
        prior = old.OUT / "stl" / stl.name
        identical = (
            sha256(stl.read_bytes()).digest() == sha256(prior.read_bytes()).digest()
        )
        if not name.startswith(("11_", "12_")):
            assert identical, name
            continue
        assert not identical
        # Boolean equivalence inside the old two-hole crown proves that both
        # the counterbore and hex seat are unchanged over their full depth.
        original = old.designs()[name].solid
        remaining = original ^ prism(trim.crown(), 10, -1)
        new = cam.designs()[name].solid
        difference = (remaining - new).volume() + (new - remaining).volume()
        assert abs(difference) < 1.0e-6
        assert abs((new - original).volume()) < 1.0e-6
        mesh = tm.load_mesh(stl)
        assert mesh.is_volume and mesh.body_count == 1
        height = 5.10 if name.startswith("11") else 6.15
        assert np.allclose(mesh.extents, [25.0, 11.8, height], atol=1.0e-4)
        assert abs(mesh.volume - new.volume()) < 1.0e-3
        assert abs(new.bounding_box()[1] + 5.9) < 1.0e-5
        report[name] = {
            "crown_difference_mm3": round(difference, 7),
            "removed_volume_mm3": round((original - new).volume(), 4),
            "size_mm": mesh.extents.round(3).tolist(),
            "seat_depth_from_inner_face_mm": m.HEAD_SEAT - head.CAP,
        }
    # Both outer studs and part of the return rings are now outside
    # the silhouette of the bars. No guard-retention claim is applicable.
    for t in np.linspace(0, 1, 185):
        loop = LineString(head.ring_path(t, 1, 1)[:, :2]).buffer(head.RING_D / 2)
        assert not trim.crown().covers(loop)
        assert head.stud(t)[1] + head.LIP_D / 2 < -5.9
    with ProcessPoolExecutor(5) as pool:
        stroke = np.array(list(pool.map(sample, range(47))))
    assert np.all(np.diff(stroke) > 0)
    results = {
        "scope": "Nominal CAD, prescribed cable paths. The exposed outer rings require physical snag and retention tests.",
        "changed_part_numbers": [11, 12],
        "axle_bars": report,
        "outer_ring_exposure_samples": 185,
        "assembly_poses": 235,
        "additional_straight_wire_poses": 235,
        "additional_single_lobe_poses": 94,
        "stroke_mm": round(stroke[-1], 5),
        "straight_wire_stroke_mm": round(
            stroke[-1] - straightening(0.0) + straightening(1.0), 5
        ),
    }
    (cam.OUT / "checks.json").write_text(json.dumps(results, indent=2) + "\n")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    run()
