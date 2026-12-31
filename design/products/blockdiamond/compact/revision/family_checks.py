"""Interchangeability, motion and optional toolpath tests for the B4 family."""

import json
from dataclasses import replace
from hashlib import sha256

import numpy as np

from design.core.geometry import mesh_of

from . import (
    checks,
    head,
    head_checks,
    model,
    printing,
    protector_checks,
    stop_checks,
    upgrade,
)
from .specs import STROKE


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n")


def inventory(spec):
    parts = model.designs(spec)
    return {int(k[:2]): model.signature(p) for k, p in parts.items()}


def contract(specs):
    """A change to one opening must be confined to the four physical lobes."""
    assert specs
    sets = {}
    marks = np.array([head.marks(sign, spec=specs[0]) for sign in (-1, 1)])
    for spec in specs:
        parts = model.designs(spec)
        ids = inventory(spec)
        assert len(parts) == len(ids) == 9 and ids.keys() == model.SHARED | model.SIZED
        assert sum(ids[i][-1] for i in model.SHARED) == 10
        assert all(ids[i][-1] == 2 and ids[i][2] == spec.key for i in model.SIZED)
        for p in parts.values():
            mesh_of(p.solid)
        assert np.isclose(head.travel(1, spec=spec), STROKE, atol=1e-6, rtol=0)
        # Compare the assembled envelopes as well as the print definitions.
        items, paths = model.build(spec=spec)
        assert len(paths) == 4
        for sign, expected in zip((-1, 1), marks, strict=True):
            assert np.allclose(head.marks(sign, spec), expected, atol=1e-8, rtol=0), (
                spec.key
            )
        lobes = [i for i in items if i.motion == "fan"]
        assert len(lobes) == 4 and all(i.color == spec.color for i in lobes)
        assert np.isclose(
            2 * max(i.geom.bounding_box()[3] for i in lobes), spec.span, atol=0.01
        )
        assert sum(i.label == "19_return" for i in items) == 4
        assert sum(i.label == "14_axle_screw" for i in items) == 2
        # Use a diameter perturbation, not a color change, to test isolation.
        variant = inventory(replace(spec, span=spec.span + 0.10))
        assert {i for i in ids if ids[i] != variant[i]} == model.SIZED, spec.key
        assert spec.key not in sets
        sets[spec.key] = ids
    for n in model.SHARED:
        assert len({items[n] for items in sets.values()}) == 1, n
    for n in model.SIZED:
        assert len({items[n][0] for items in sets.values()}) == len(sets), n
    common = sets[specs[0].key]
    return {
        "shared_printed_pieces": 10,
        "size_specific_printed_pieces": 4,
        "common_mesh_sha256": {str(n): common[n][0] for n in sorted(model.SHARED)},
        "lobe_mesh_sha256": {
            k: [parts[i][0] for i in sorted(model.SIZED)] for k, parts in sets.items()
        },
        "stroke_mm": STROKE,
        "common_wire_marks_mm": {
            "inner": marks[0].round(4).tolist(),
            "outer": marks[1].round(4).tolist(),
        },
        "span_change_affects_only": [6, 7],
    }


def shared_cad(output):
    """The same installed body and guard serve every size."""
    shared = output / "shared"
    write(shared / "body-checks.json", checks.shared_checks())
    write(
        shared / "protector-checks.json",
        {
            "base": protector_checks.base(),
            "receivers": protector_checks.receivers(),
            "retention": protector_checks.assembly(),
        },
    )


def cad(spec, output, quick=False):
    root = output / spec.key
    root.mkdir(parents=True, exist_ok=True)
    head_checks.run(spec=spec, output=root, quick=quick)
    write(root / "body-checks.json", checks.assembly_checks(spec, quick))
    write(root / "stop-checks.json", stop_checks.cad(spec))
    write(root / "protector-checks.json", protector_checks.travel(spec, quick))
    print(
        f"{spec.label} {spec.size}: assembly, stop and both cover docks passed",
        flush=True,
    )


def check_plates(output, specs):
    """Require all shared jobs and the requested lobe jobs from one export."""
    checks.toolpaths.cache_clear()
    shared = output / "shared"
    for root, names in [
        (shared, printing.SHARED),
        *((output / s.key, ["lobes"]) for s in specs),
    ]:
        jobs = json.loads((root / "jobs.json").read_text())
        for key in names:
            if "gcode_sha256" not in jobs[key]:
                raise ValueError(
                    f"Missing Studio slice for {root.name}/{key}. Build with --slicer."
                )
            entry = json.loads((root / "slices" / key / "job.json").read_text())
            assert entry == jobs[key], (root, key)
            assert (
                sha256((root / "plates" / entry["file"]).read_bytes()).hexdigest()
                == entry["sha256"]
            )
            for obj in entry["objects"]:
                path = root / "stl" / obj["stl"]
                assert sha256(path.read_bytes()).hexdigest() == obj["source_sha256"]
    write(
        shared / "body-paths.json",
        {
            "frame": checks.shaft_paths("frame", 1, shared),
            "test_tip": checks.shaft_paths("fit", 21, shared),
            "thumb_rest": checks.thumb_rest(shared),
            "fit": upgrade.bore("fit", 22, output=shared),
            "loop": upgrade.bore("grip", 2, output=shared),
            "replacement": upgrade.inspect(output=shared),
            "contact": stop_checks.sliced(shared),
        },
    )
    write(
        shared / "protector-paths.json",
        {
            "guard": protector_checks.inspect_slice(shared / "slices" / "guard"),
            "docks": protector_checks.inspect_catches(shared / "slices"),
        },
    )
    for spec in specs:
        root = output / spec.key
        head_checks.sliced(spec=spec, output=root)
        write(
            root / "body-paths.json",
            {
                "guide": checks.channels("frame", 1, shared, spec),
                "trigger": checks.channels("grip", 5, shared, spec),
            },
        )
        print(
            f"{spec.label} {spec.size}: shared slides, wires and lobe paths passed",
            flush=True,
        )
    checks.toolpaths.cache_clear()
