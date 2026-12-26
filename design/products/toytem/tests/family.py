"""Print IDs, material assignments and mesh identity across the live family."""

from dataclasses import replace
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from cams.Toytem.src.v3 import export
from cams.Toytem.src.v3.check_finish import check_dip
from design.core.geometry import mesh_of
from design.products.toytem import printing
from design.products.toytem.assemblies.cam import Toytem
from design.products.toytem.specs import RED, SIZES
from shared.cams.paths import ROOT, TOYTEM

# Keep the service IDs stable across the CAD, instructions and both split plates.
NAMES = (
    "Frame",
    "Trigger face",
    "Trigger back with logo",
    "Axle sleeve",
    "Nut cap",
    "Front spring",
    "Rear spring",
    "Front inner lobe",
    "Front outer lobe",
    "Rear inner lobe",
    "Rear outer lobe",
    "Spare front spring",
    "Spare rear spring",
    "Front pivot pin",
    "Rear pivot pin",
    "Plain screw cover",
)
IDS = frozenset(range(1, len(NAMES) + 1))
LOBES = frozenset(range(8, 12))


def verify_red():
    """Opt-in check of the Red release. A future shared part can change independently."""
    if not __debug__:
        raise RuntimeError(
            "Red verification requires assertions. Run Python without -O."
        )
    manifest = ROOT / "releases/toytem/v3.10/SHA256SUMS"
    entries = [row.split(maxsplit=1) for row in manifest.read_text().splitlines()]
    expected = {name: digest for digest, name in entries}
    assert len(expected) == 4, manifest
    cam = Toytem.reference(RED)
    spec = printing.plate_spec(cam)
    zones = export.layout(cam.print_parts(), spec=spec)
    # Never write into the checked-in Red kit. Compare the compressed files,
    # including the profile, support painting, full STL set and both cap options.
    with TemporaryDirectory() as temp:
        output = Path(temp)
        export.write_project(
            zones,
            output / f"{export.TITLE} A1.3mf",
            output / f"{export.TITLE} STLs.zip",
            spec=spec,
            include_caps=True,
        )
        assert {f.name for f in output.iterdir()} == expected.keys(), manifest
        for name, digest in expected.items():
            for path in (TOYTEM / "prints/Red-V3" / name, output / name):
                assert sha256(path.read_bytes()).hexdigest() == digest, path
    print(
        "Red V3.10 release and fresh build match all four SHA-256 entries.",
        flush=True,
    )


def _meshes(cam):
    """Include winding and print orientation. Volume alone misses handedness."""
    parts = cam.print_parts()
    ids = {}
    for i, (name, color, solid, support) in enumerate(parts, 1):
        assert name == NAMES[i - 1] and support == (i == 1), (cam.title, i, name)
        assert color == ("white" if 4 <= i <= 13 else "black"), (cam.title, i, color)
        body = mesh_of(solid)
        assert abs(body.bounds[0, 2]) < 1e-5 and body.volume > 0
        ids[i] = sha256(body.triangles.astype("<f4").tobytes()).digest()
    assert ids.keys() == IDS
    assert ids[6] == ids[12] and ids[7] == ids[13], cam.title
    assert ids[14] == ids[15], cam.title
    return ids


def _plates(cam):
    # One common frame mesh belongs on the size plate because its stripe changes.
    full = printing.plate_spec(cam)
    sized = printing.plate_spec(cam, "sized")
    common = printing.plate_spec(cam, "shared")
    assert cam.sized_ids == LOBES and cam.shared_ids == IDS - LOBES
    assert common.numbers == cam.shared_ids - {1}
    assert len(cam.covers) == cam.trigger_screw_count == 1
    assert full.accent_ids == {16}
    assert not common.accent_ids and common.black_brim == "auto_brim"
    assert (
        next(
            p.color
            for p in export.layout(cam.print_parts(), spec=full)[full.accent]
            if p.label.startswith("16 ")
        )
        == full.accent
    )
    assert printing.plate_spec(cam, "trigger").numbers == {2, 3, 16}
    for plan in (full, sized, common):
        assert plan.keyed_grip and plan.grip is cam.grip
        assert plan.spring_spec == cam.spring_spec
        assert plan.axle_spec == cam.axle_spec
        assert plan.logo_part == cam.logo_part == 3
    assert sized.numbers == cam.sized_ids | {1}
    assert full.numbers == sized.numbers | common.numbers == IDS
    for spec in (full, sized):
        assert spec.accent == cam.spec.name.lower() and spec.color == cam.spec.color
        assert spec.clock_deg == cam.spec.clock_deg


def _red_spring_plate(cam):
    parts = cam.print_parts()
    normal = export.layout(parts, spec=printing.plate_spec(cam))
    alternate = export.layout(parts, spec=printing.plate_spec(cam, "red-springs"))
    assert list(alternate) == ["red", "black", "white"]
    assert {int(p.label[:2]) for p in alternate["red"]} == {6, 7, 12, 13, 16}
    expected = {p.label: p for group in normal.values() for p in group}
    for color, group in alternate.items():
        for part in group:
            original = expected.pop(part.label)
            assert part.color == color == ("red" if part.spring else original.color)
            assert part.support == original.support
            # Both full kits keep the same orientation. Only placement and color differ.
            actual = part.body.triangles - part.body.bounds.mean(0)
            target = original.body.triangles - original.body.bounds.mean(0)
            assert np.allclose(actual, target, atol=1e-5, rtol=0), part.label
    assert not expected


def _lip_width():
    # A thin interior fill at Z3.2 must not set the allowable perimeter step.
    rows = np.array(
        [
            [-1, y, 1, y, h, 0.42]
            for h, y in zip(
                np.arange(0.2, 9.01, 0.2),
                np.r_[0, np.linspace(0, 3.35, 44)],
                strict=True,
            )
        ]
    )
    rows = np.vstack((rows, [-1, -1, 1, -1, 3.2, 0.13]))
    check_dip(rows)
    # Move the thin line to the outer edge. It now fails the overlap test.
    rows[-1, [1, 3]] = rows[15, 1] + 0.15
    try:
        check_dip(rows)
    except AssertionError:
        return
    raise AssertionError("Insufficient overlap at the lip went undetected.")


def check(cams):
    # A single-size run still checks compatibility with its two live neighbors.
    members = {k: Toytem(s) for k, s in SIZES.items()}
    assert len({c.spec.size for c in cams}) == len(cams)
    for cam in cams:
        assert members[cam.spec.size].spec.name == cam.spec.name
        members[cam.spec.size] = cam
    fingerprints = {}
    for size, cam in members.items():
        _plates(cam)
        fingerprints[size] = _meshes(cam)
    _red_spring_plate(members["1.50"])
    _lip_width()
    for i in IDS:
        variants = {parts[i] for parts in fingerprints.values()}
        assert len(variants) == (len(members) if i in LOBES else 1), (i, NAMES[i - 1])
    # A change to Blue's window must propagate to all four of its lobes only.
    small = members["1.25"]
    x0, x1, y, r = small.spec.window
    updated = replace(small.spec, window=(x0, x1, y, r - 0.10))
    changed = _meshes(Toytem(updated))
    assert {i for i in IDS if changed[i] != fingerprints["1.25"][i]} == LOBES
    for size, cam in members.items():
        assert _meshes(Toytem(cam.spec)) == fingerprints[size], size
    print(
        "16 stable print IDs. 12 shared meshes. Only Blue lobes 08–11 changed in the window test.",
        flush=True,
    )
