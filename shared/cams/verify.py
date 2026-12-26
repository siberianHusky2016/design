"""Check the exported geometry, nominal return path, grip and gravity.

This is a kinematic check of tabletop toys. It cannot measure actual friction,
fastener retention, long-term creep or return reliability.
"""

import json
import xml.etree.ElementTree as ET
from functools import lru_cache
from itertools import combinations, pairwise
from math import pi
from zipfile import ZipFile

import numpy as np
import trimesh
from scipy.optimize import brentq
from shapely import affinity as af
from shapely.geometry import Point, Polygon, box

from cams.Needle.src.needle import (
    GRIP_X,
    lettering,
    opening,
    stem_outline,
    trigger_outline,
    trim,
)
from cams.Toytem.src import toytem
from design.components.printing.bambu import ORIGINS, SETTINGS
from shared.cams import model as cam
from shared.cams.contours import INNER, THUMB_Y
from shared.cams.export_kits import OUT, color_paths, kits, pack, toytem_plates
from shared.cams.model import (
    CAP,
    OPEN,
    PULL,
    SPLIT_BOSS,
    angle_at,
    build,
    circle,
    crank,
    finger_height,
    mesh_of,
    reach,
    slot,
)
from shared.cams.paths import prints

EPS = 1e-5


@lru_cache(maxsize=128)
def sections(solid):
    # At each axial shoulder, split off a slab and project *all* its faces.
    # This conservative envelope includes the widest part of each roundover.
    # Using a single mid-plane slice would miss some curved edges.
    mesh = solid.to_mesh()
    heights = mesh.vert_properties[mesh.tri_verts, 2].astype(float)
    z = np.unique(np.round(heights[np.ptp(heights, axis=1) < 1e-7, 0], 5))
    result = []
    for lo, hi in pairwise(z):
        slab = solid
        if lo > z[0]:
            slab = slab.trim_by_plane((0, 0, 1), lo)
        if hi < z[-1]:
            slab = slab.trim_by_plane((0, 0, -1), -hi)
        cut = slab.project()
        shape = Polygon()
        for contour in cut.to_polygons():
            shape = shape.symmetric_difference(Polygon(contour))
        assert cut.area() > 0 and shape.is_valid and abs(shape.area - cut.area()) < 0.0001
        result.append((lo, hi, shape))
    return result


def layers(parts):
    for part in parts:
        p = part.matrix
        xy = [*p[0, :2], *p[1, :2], p[0, 3], p[1, 3]]
        for lo, hi, poly in sections(part.solid):
            z = sorted(p[2, 3] + p[2, 2] * np.array([lo, hi]))
            yield part.name, *z, af.affine_transform(poly, xy)


def clear(parts, split, d, other, sweep=False):
    """Detect positive-volume overlap, including enclosed or hidden components."""
    # The two side eyes print on their sides. Their static keyed joints
    # are checked in 3D in check_side_eyes. Moving parts stop above them.
    solids = list(layers([p for p in parts if not p.name.startswith("Side eye")]))
    if split:
        assert (
            min(
                poly.bounds[1]
                for name, _, _, poly in solids
                if name not in ("Core", "Front cheek", "Rear cheek", "Press bridge")
            )
            > -124.8
        )
    for (a, l, h, p), (b, m, n, q) in combinations(solids, 2):
        if a == b or min(h, n) - max(l, m) < EPS or not p.intersects(q):
            continue
        area = p.intersection(q).area
        assert area < EPS, (d, other, a, b, "overlap mm2", area)
    # Through-gauges extend through the full thickness. Place both fingertips
    # on the bar closest to the head, which the fingers contact first.
    tangent = finger_height(split) - min(d, other)
    centre = toytem.THUMB_Y if split else THUMB_Y
    grip = toytem.FINGER_X if split else GRIP_X
    # With a split trigger the other bar can be anywhere above this one.
    # Sweep the two fingertips up to the open position to cover every height.
    tests = [circle(30, 0, centre)]
    for x in (-grip, grip):
        if sweep and min(d, other) > OPEN:
            tests.append(slot(x, tangent, finger_height(split) - OPEN, 20))
        else:
            tests.append(circle(20, x, tangent))
    for name, _, _, poly in solids:
        for i, gauge in enumerate(tests):
            if gauge.intersects(poly):
                assert gauge.intersection(poly).area < EPS, (name, "hand gauge", i, d, other)


@lru_cache(None)
def mass_geometry(solid):
    m = mesh_of(solid)
    return m.volume * 1.27e-6, np.r_[m.center_mass, 1.0]  # kg, solid PETG assumed


def gravity(split, d, spec=None, group="front"):
    # Virtual work for a vertical head-up toy, one moving face for Split.
    def energy(x):
        e = 0.0
        for p in build(split, x, spec=spec):
            if p.group != group:
                continue
            mass, com = mass_geometry(p.solid)
            e += 9.81 * mass * (p.matrix @ com)[1]
        return e

    return (energy(d) - energy(d + 0.001)) / 0.001


def bands(split, spec=None):
    # 1 mm assumed radial wall. Each path has two straight segments and
    # two semicircles. The flat band length is half the centerline length.
    boss = SPLIT_BOSS if split else 0.0
    free = 25.4 if split else 63.5
    lengths = [d - boss + pi * (6 + 1) / 2 for d in [OPEN, spec.pull if spec else PULL]]
    print(
        "Band lay-flat path",
        np.round(lengths, 2),
        "mm, stretch ratios",
        np.round(np.array(lengths) / free, 3),
    )
    assert free < lengths[0]
    # At full opening a larger loop clears BOTH outer lips at once.
    # Test the entire approach from outboard down to the seating plane.
    outer = CAP + 0.8
    approach = slot(0, -boss, -OPEN, outer + 2) - slot(0, -boss, -OPEN, outer)
    floor = 12 if split else 18.6
    for name, lo, hi, p in layers(
        [p for p in build(split, spec=spec) if not p.name.startswith("Side eye")]
    ):
        if max(hi, -lo) > floor + EPS:
            assert approach.intersection(p).area < EPS, (name, "band mounting path")
    print("Slip-over ratio at open", round((OPEN - boss + pi * (outer + 1) / 2) / free, 3))


def check_grip(split):
    if split:
        mark = toytem.marking()
        assert (toytem.press_ext() - toytem.press_gap()).contains(mark)
        # Only the front cheek has the 0.6 mm lettering recess.
        for spec in (None, *cam.SIZES.values()):
            front = cam.frame(True, spec=spec)
            rear = cam.frame(True, rear=True, spec=spec)
            assert np.isclose(rear.volume() - front.volume(), cam.prism(mark, 0.6).volume())
        assert toytem.short_outline().bounds[1] - PULL > -109.5
        return
    x0, y0, x1, y1 = opening().bounds
    assert np.allclose((x1 - x0, y1 - y0), (2 * INNER[0], 2 * INNER[1]))
    shell = stem_outline(False)
    for rear in [False, True]:
        name = lettering(False, rear)
        assert shell.contains(name) and shell.contains(trim())
        assert name.distance(trim()) > 1 and name.distance(shell.boundary) > 1.4
    assert trigger_outline().bounds[1] - PULL > -108.6


def check_side_eyes():
    parts = build(True)
    for eye in [p for p in parts if p.name.startswith("Side eye")]:
        socket = eye.solid.transform(eye.matrix[:3])
        assert socket.bounding_box()[4] <= -124.8 + EPS
        assert min(abs(socket.bounding_box()[i]) for i in [0, 3]) > 15
        for other in parts:
            if other is not eye:
                mate = other.solid.transform(other.matrix[:3])
                assert (socket ^ mate).volume() < EPS, (eye.name, other.name)
    print("Transverse side eyes clear the 30 mm thumb and both press tabs fit.")


def verify_color_plates(spec=None):
    def metadata(node):
        return {v.get("key"): v.get("value") for v in node.findall("metadata")}

    expected = toytem_plates(spec)
    folder, project = color_paths(OUT, spec)
    parts = {p.name: p for p in build(True, spec=spec)}
    with ZipFile(project) as z:
        profile = json.loads(z.read(SETTINGS))
        settings = ET.fromstring(z.read("Metadata/model_settings.config"))
        model = ET.fromstring(z.read("3D/3dmodel.model"))
    assert profile["filament_colour"] == [color for _, color, _ in expected]
    objects = {x.get("id"): metadata(x) for x in settings.findall("object")}
    shapes = {node.get("id"): node for node in model.findall(".//{*}object")}
    transforms = {
        x.get("objectid"): np.fromstring(x.get("transform"), sep=" ")
        for x in model.findall(".//{*}item")
    }
    names = []
    for filament_id, (plate, (title, color, bodies), (dx, dy), count) in enumerate(
        zip(settings.findall("plate"), expected, ORIGINS, [33, 6, 4], strict=True), 1
    ):
        assert len(bodies) == count and metadata(plate)["plater_name"] == title
        stl = load_plate(folder / (title + ".stl"), count)
        check_spacing(bodies)
        assert np.allclose(
            stl.triangles,
            np.concatenate([mesh.triangles for _, mesh in bodies]),
            atol=0.00003,
            rtol=0,
        )
        for inst, (label, mesh) in zip(plate.findall("model_instance"), bodies, strict=True):
            oid = metadata(inst)["object_id"]
            assert objects[oid]["name"] == label and int(objects[oid]["extruder"]) == filament_id
            part = shapes[shapes[oid].find(".//{*}component").get("objectid")]
            assert part.get("name") == label and int(part.get("pindex")) == filament_id - 1
            pts = np.array(
                [[float(v.get(k)) for k in "xyz"] for v in part.iterfind(".//{*}vertex")]
            )
            faces = np.array(
                [
                    [int(v.get(k)) for k in ("v1", "v2", "v3")]
                    for v in part.iterfind(".//{*}triangle")
                ]
            )
            xf = transforms[oid]
            world = pts @ xf[:9].reshape((3, 3)) + xf[9:] - [dx, dy, 0.0]
            assert np.allclose(world, mesh.vertices, atol=2e-6, rtol=0) and np.array_equal(
                faces, mesh.faces
            )
            check_handedness(world, parts[label])
            assert parts[label].color == color
            names.append(label)
    assert len(transforms) == len(objects) == len(names) == len(set(names)) == 43
    assert set(names) == set(parts)
    print(project.name, "43 parts verified against the CAD.")


def verify_plate(name, parts):
    """Check flat STL and all individual, named 3MF meshes against the CAD."""
    nominal = pack(parts)
    folder = prints(name)
    raw = load_plate(folder / (name + ".stl"), len(parts))
    assert np.allclose(
        raw.triangles,
        trimesh.util.concatenate([m for _, m in nominal]).triangles,
        atol=0.00003,
        rtol=0,
    )
    with ZipFile(folder / (name + ".3mf")) as z:
        root = ET.fromstring(z.read("3D/3dmodel.model"))
    models = root.findall(".//{*}object")
    assert len(models) == len(parts) == len(root.findall(".//{*}item"))
    check_spacing(nominal)
    for obj, (label, m), part in zip(models, nominal, parts, strict=True):
        assert obj.get("name") == label
        v = np.array(
            [[float(x.get(k)) for k in ("x", "y", "z")] for x in obj.iterfind(".//{*}vertex")]
        )
        f = np.array(
            [[int(x.get(k)) for k in ("v1", "v2", "v3")] for x in obj.iterfind(".//{*}triangle")]
        )
        assert np.allclose(v, m.vertices, atol=1e-6, rtol=0) and np.array_equal(f, m.faces)
        check_handedness(v, part)
    print(name, len(parts), "flat solids, named meshes and handedness OK")


def load_plate(path, count):
    raw = trimesh.load_mesh(path)
    pieces = raw.split(only_watertight=False, repair=False)
    assert len(pieces) == count and all(m.is_volume for m in pieces), path
    return raw


def check_handedness(v, part):
    # Recover a proper rigid transform, including for the transverse eyes.
    # A reflected keyed pad cannot be assembled on its intended side.
    assert abs(v[:, 2].min()) < EPS
    target = part.placed().vertices
    a = v - v.mean(axis=0)
    b = target - target.mean(axis=0)
    u, _, vt = np.linalg.svd(a.T @ b)
    rot = u @ vt
    assert np.linalg.det(rot) > 0.999 and np.allclose(a @ rot, b, atol=2e-5, rtol=0), part.name


def check_spacing(bodies):
    boxes = [box(*mesh.bounds[:, :2].flatten()) for _, mesh in bodies]
    assert all(box(18, 5, 251, 251).covers(b) for b in boxes)
    assert min(a.distance(b) for a, b in combinations(boxes, 2)) >= 3.999


def check_stops(spec, parts):
    # Measure the aperture on both printed cheeks. The outside edges of
    # the two 6 mm runners must actually contact the ends at the stated limits.
    for name in ("Front cheek", "Rear cheek"):
        cuts = parts[name].solid.slice(1).to_polygons()
        (hole,) = [
            Polygon(c) for c in cuts if np.ptp(c[:, 0]) < 7 and Polygon(c).contains(Point(0, -70))
        ]
        expected = (-3.3, -spec.pull - cam.TRACK - 3, 3.3, -OPEN + 3)
        assert np.allclose(hole.bounds, expected, atol=1e-5, rtol=0)
    for d in (OPEN - 0.01, spec.pull + 0.01):
        try:
            angle_at(d, spec)
        except ValueError:
            continue
        raise AssertionError("Stroke outside the guide permitted")


def check_travel(spec):
    ds = np.linspace(OPEN, spec.pull, 211)
    angles = np.array([angle_at(d, spec) for d in ds])
    assert np.allclose([cam.drop(a, spec) for a in angles], ds, atol=1e-7, rtol=0)
    # A positive slope of post separation vs closing rotation means tension
    # reopens the linkage at every sample, with no dead center in the stroke.
    lever = np.diff(ds) / -np.diff(np.deg2rad(angles))
    assert min(lever) > 5
    joint = np.array([crank(a, spec) for a in angles])
    pitches = np.hypot(joint[:, 0] - cam.EYE_X, joint[:, 1] + ds)
    assert np.allclose(pitches, cam.link_pitch(spec), rtol=0, atol=1e-6)
    for size, nominal in (("large", spec.front), ("small", spec.rear)):
        profile = cam.lobe_face(size, spec)
        # The axle, follower and two windows must remain separate.
        assert len(profile.interiors) == 4
        rings = [profile.exterior, *profile.interiors]
        web = min(a.distance(b) for a, b in combinations(rings, 2))
        assert web > 2, (size, web)
        shapes = [af.rotate(profile, a, origin=(0, 0)) for a in angles]
        edges = np.array([p.bounds[2] for p in shapes])
        assert abs(2 * edges[0] - nominal) < 0.02 and np.all(np.diff(edges) < 0)
        margin = min(edges - joint[:, 0] - 5.6)
        seat = min(p.distance(Point(0, -SPLIT_BOSS)) for p in shapes) - CAP / 2
        assert margin > 0.6 and seat > 2, (spec.number, size, margin, seat)
        print(
            size,
            "pulled/open mm",
            np.round(2 * edges[[-1, 0]], 2),
            "min link, seat, web mm",
            np.round([margin, seat, web], 3),
        )
    print("Min opening lever (mm)", round(min(lever), 2))
    # Sensitivity only. Model 0.6 mm more effective linkage displacement
    # from accumulated play. Do not extend the physical slots in the model.
    angle = brentq(lambda a: cam.drop(a, spec) - spec.pull - 0.6, -88, cam.A0)
    rim = af.rotate(cam.lobe_face("large", spec), angle, origin=(0, 0))
    reserve = rim.distance(Point(0, -SPLIT_BOSS)) - CAP / 2
    assert reserve > 0.9
    print("Seat clearance with 0.6 mm extra effective stroke (mm)", round(reserve, 3))


def wall_contact(spec, gaps):
    """Release inside a straight or stepped slot with the axle 26 mm in."""
    stops = cam.contact_positions(spec, gaps)
    region = box(-100, -26, 100, 60)
    paired = [("Front", gaps[0]), ("Rear", gaps[1])]
    for frac in (0, 0.5, 1):
        positions = [spec.pull + frac * (u - spec.pull) for u in stops]
        parts = build(True, *positions, returns="bands", spec=spec)
        clear(parts, True, *positions)
        contacts = set()
        for name, lo, hi, p in layers([p for p in parts if not p.name.startswith("Side eye")]):
            q = p.intersection(region)
            if q.is_empty:
                continue
            # Check the actual printed profile on each side of the midplane.
            for (prefix, gap), visible in zip(paired, (hi > 0, lo < 0), strict=True):
                if not visible:
                    continue
                for suffix, x in ((" inner", -q.bounds[0]), (" outer", q.bounds[2])):
                    clearance = gap / 2 - x
                    if frac == 1 and name == prefix + suffix:
                        assert abs(clearance) < 0.02, (name, clearance)
                        contacts.add(name)
                    else:
                        assert clearance > 0.02, (name, clearance)
        if frac == 1:
            assert len(contacts) == 4
    print("Slot mm", gaps, "both walls contacted at travel mm", np.round(np.array(stops) - OPEN, 2))


def verify_numbered():
    # Preserve Totem's relative color order across the available filaments.
    by_span = sorted(cam.SIZES.values(), key=lambda spec: spec.front)
    assert [(s.number, s.accent, s.color) for s in by_span] == [
        (1, "Blue", cam.ACCENT_BLUE),
        (2, "Red", cam.RED),
        (3, "Orange", cam.ORANGE),
    ]
    kits_by_size = []
    for spec in cam.SIZES.values():
        verify_color_plates(spec)
        parts = {p.name: p for p in build(True, spec=spec)}
        kits_by_size.append(parts)
        for face in ("Front", "Rear"):
            cap = parts[face + " axle cap"].solid
            # The bed-facing layer must be a solid disc, with no size recess.
            (outline,) = cap.slice(0.1).to_polygons()
            assert Polygon(outline).contains(circle(8))
        check_stops(spec, parts)
        check_travel(spec)
        bands(True, spec)
        for d in np.linspace(OPEN, spec.pull, 65):
            together = build(True, d, d, "bands", spec=spec)
            # Front and rear mechanisms occupy disjoint Z intervals. Each
            # moving half can clear the fixed parts independently of the other.
            for p in together:
                if p.group == "fixed":
                    continue
                z0, z1 = p.solid.bounding_box()[2::3]
                z = p.matrix[2, 3] + p.matrix[2, 2] * np.array([z0, z1])
                assert (min(z) if p.group == "front" else -max(z)) >= 0.8 - EPS
            clear(together, True, d, d, sweep=True)
            other = OPEN + spec.pull - d
            clear(build(True, d, other, "bands", spec=spec), True, d, other)
        straight, stepped = cam.BENCH_GAPS[spec.number]
        wall_contact(spec, (straight, straight))
        wall_contact(spec, stepped)
        print(
            "Head-up gravity at open, front and rear, excluding friction (N)",
            np.round([gravity(True, OPEN, spec, face) for face in ("front", "rear")], 3),
        )
    # Identify common spares by their actual print solids, including handedness.
    shared = set()
    for name in kits_by_size[0]:
        solids = []
        for kit in kits_by_size:
            p = kit[name]
            mesh = p.solid.to_mesh()
            solids.append(
                (
                    mesh.vert_properties.tobytes(),
                    mesh.tri_verts.tobytes(),
                    np.linalg.det(p.matrix[:3, :3]) < 0,
                )
            )
        if len(set(solids)) == 1:
            shared.add(name)
    changed = {
        side + " " + item
        for side in ("Front", "Rear")
        for item in ("inner", "outer", "cheek", "link left", "link right")
    }
    assert kits_by_size[0].keys() - shared == changed and len(shared) == 33
    print("33 common parts including two plain caps, 10 fitted parts per kit")


def main(product=None):
    for title, parts in kits(product).items():
        verify_plate(title, parts)
    if product != "Needle":
        check_motion(True, ("large", "small"))
        check_side_eyes()
        verify_color_plates()
        verify_numbered()
    if product != "Toytem":
        check_motion(False, ("narrow",))


def check_motion(split, sizes):
    check_grip(split)
    for size in sizes:
        ds = np.linspace(OPEN, PULL, 211)
        edges = np.array([reach(size, d) for d in ds])
        assert np.all(np.diff(edges) < 0)
        follower = np.array([crank(angle_at(d))[0] + 5.6 for d in ds])
        # The link head must not be the widest point in a mock crack.
        assert min(edges - follower) > 0.3
        print(
            size,
            "open / pulled mm",
            np.round(2 * edges[[0, -1]], 2),
            "minimum lateral link margin",
            round(min(edges - follower), 2),
        )
    bands(split)
    # Also check independent strokes on the two halves of Toytem.
    for d in np.linspace(OPEN, PULL, 43):
        for rear in [d, OPEN + PULL - d] if split else [d]:
            clear(build(split, d, rear, "bands"), split, d, rear)
    print("Passed nominal interference and grip checks for", "Toytem" if split else "Needle")
    print("Gravity at release, excluding bands (N)", round(gravity(split, OPEN), 3))


if __name__ == "__main__":
    main()
