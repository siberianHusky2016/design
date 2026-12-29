"""Print IDs, material assignments and mesh identity across the live family."""

from dataclasses import replace
from hashlib import sha256

import numpy as np
from shapely import Polygon, polygons, union_all

from design.core.geometry import mesh_of
from design.products.toytem import export, printing
from design.products.toytem.assemblies.cam import Toytem
from design.products.toytem.specs import SIZES

from ..check_plate import check_dip

# Keep the service IDs stable across the CAD, instructions and both split plates.
NAMES = {
    1: "Frame",
    2: "Trigger face",
    3: "Trigger back with logo",
    4: "Axle sleeve",
    5: "Nut cap",
    6: "Front spring",
    7: "Rear spring",
    8: "Front inner lobe",
    9: "Front outer lobe",
    10: "Rear inner lobe",
    11: "Rear outer lobe",
    14: "Front pivot pin",
    15: "Rear pivot pin",
    16: "Plain screw cover",
}
IDS = frozenset(NAMES)
LOBES = frozenset(range(8, 12))


def _meshes(cam):
    """Include winding and print orientation. Volume alone misses handedness."""
    parts = cam.print_parts()
    ids = {}
    for i, (name, color, solid, support) in parts.items():
        assert name == NAMES[i] and support == (i == 1), (cam.title, i, name)
        assert color == ("white" if 4 <= i <= 11 else "black"), (cam.title, i, color)
        body = mesh_of(solid)
        assert abs(body.bounds[0, 2]) < 1e-5 and body.volume > 0
        ids[i] = sha256(body.triangles.astype("<f4").tobytes()).digest()
    assert ids.keys() == IDS
    assert ids[14] == ids[15], cam.title
    return ids


def _plates(cam):
    # One common frame mesh belongs on the size plate because its stripe changes.
    full = printing.plate_spec(cam)
    sized = printing.plate_spec(cam, "sized")
    common = printing.plate_spec(cam, "shared")
    assert cam.sized_ids == LOBES and cam.shared_ids == IDS - LOBES
    assert common.numbers == cam.shared_ids - {1}
    assert full.numbers == IDS
    assert common.numbers.isdisjoint(sized.numbers)
    assert len(common.numbers) == 9 and len(sized.numbers) == 5
    assert len(cam.covers) == cam.trigger_screw_count == 1
    assert not full.accent_ids and full.black_brim == "auto_brim"
    assert not common.accent_ids and common.black_brim == "auto_brim"
    assert sized.black_brim == "outer_only"
    for plan in (full, common, printing.plate_spec(cam, "trigger")):
        groups = export.layout(cam.print_parts(), spec=plan)
        printed = [p for group in groups.values() for p in group]
        assert sorted(int(p.label[:2]) for p in printed) == sorted(plan.numbers)
        assert [int(p.label[:2]) for p in printed if p.spring] == (
            [6, 7] if plan in (full, common) else []
        )
        (plug,) = [p for p in groups["black"] if p.label.startswith("16 ")]
        assert plug.color == "black"
    assert printing.plate_spec(cam, "trigger").numbers == {2, 3, 16}
    for plan in (full, sized, common):
        assert plan.grip is cam.grip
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
    assert {int(p.label[:2]) for p in alternate["red"]} == {6, 7}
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


def _frame_brims(cam):
    """Protect the three frame contact patches without adding a brim to the grip."""
    for kind in ("kit", "red-springs", "sized", "shared", "trigger"):
        spec = printing.plate_spec(cam, kind)
        parts = export.layout(cam.print_parts(), spec=spec)
        printed = export.color_zones(parts, spec=spec)
        brims = [p for p in printed["black"] if not p.label[:2].isdigit()]
        if kind == "trigger":
            assert (
                len(spec.groups) == 1
                and dict(spec.print_overrides)["brim_width"] == "0"
            )
        if kind in ("sized", "shared", "trigger"):
            assert not brims, kind
            continue
        assert spec.black_brim == "auto_brim"
        assert sorted(p.label for p in brims) == [
            f"Discard - frame brim {n}" for n in (1, 2, 3)
        ]
        # The two feet and the head are separate at the first layer center.
        # Compare the actual contours, not the bounding box of the raised rails.
        frame = next(p for p in parts["black"] if p.label.startswith("01 "))
        origin = spec.frame_origin(frame)
        contours = spec.frame().rotate((0, -90, 0)).translate(origin).slice(0.10)
        patches = [Polygon(ring) for ring in contours.to_polygons()]
        assert len(patches) == 3
        for brim in brims:
            mesh = brim.body
            assert brim.color == "black" and not brim.support
            assert np.allclose(mesh.bounds[:, 2], [0, 0.2])
            top = union_all(
                polygons(mesh.triangles[mesh.face_normals[:, 2] > 0.99, :, :2])
            )
            (hole,) = top.interiors
            inner = Polygon(hole)
            (patch,) = [p for p in patches if inner.contains(p)]
            patches.remove(patch)
            gap = top.distance(patch)
            assert np.isclose(gap, 0.15, atol=0.005), (kind, brim.label, gap)
            assert inner.boundary.hausdorff_distance(patch.buffer(0.15).boundary) < 0.01
            for part in parts["black"]:
                if part is not frame:
                    assert part.footprint.disjoint(top), (kind, brim.label, part.label)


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


def _rounded_noses(members):
    """Check the cut contours, including the heel between the tread and base."""
    offsets = []
    for size in ("1.25", "1.50", "1.80"):
        outline = np.asarray(members[size].lobe_profile().exterior.coords)
        nose = outline[np.argmin(outline[:, 0])]
        offsets.append(-nose[1])
    # The old Red heel extended to the full width 10.3 mm below the axle.
    assert 0 < offsets[2] < offsets[1] < offsets[0] < 3.0, offsets
    red = members["1.50"]
    spans = [red.pair_span(t, 0, 1) for t in (0, 1)]
    assert np.allclose(spans, (52.20, 31.94), atol=0.01, rtol=0), spans


def check(cams):
    # A single-size run still checks compatibility with its two live neighbors.
    members = {k: Toytem(s) for k, s in SIZES.items()}
    assert len({c.spec.size for c in cams}) == len(cams)
    for cam in cams:
        assert members[cam.spec.size].spec.name == cam.spec.name
        members[cam.spec.size] = cam
    _rounded_noses(members)
    fingerprints = {}
    for size, cam in members.items():
        _plates(cam)
        fingerprints[size] = _meshes(cam)
    _red_spring_plate(members["1.50"])
    _frame_brims(members["1.50"])
    _lip_width()
    for i in IDS:
        variants = {parts[i] for parts in fingerprints.values()}
        assert len(variants) == (len(members) if i in LOBES else 1), (i, NAMES[i])
    # A change to Blue's window must propagate to all four of its lobes only.
    small = members["1.25"]
    x0, x1, y, r = small.spec.window
    updated = replace(small.spec, window=(x0, x1, y, r - 0.10))
    changed = _meshes(Toytem(updated))
    assert {i for i in IDS if changed[i] != fingerprints["1.25"][i]} == LOBES
    for size, cam in members.items():
        assert _meshes(Toytem(cam.spec)) == fingerprints[size], size
    print(
        "14 installed prints. 10 shared meshes. Only Blue lobes 08–11 changed in the window test.",
        flush=True,
    )
