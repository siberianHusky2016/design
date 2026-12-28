"""B4 direct-cable prototype grouped A1 projects and offline trial slices.

Run after exporting parts.json and the matching STLs. To trial slice locally:
python -m design.products.blockdiamond.direct.plates --slice-env /path/to/setup.sh
The shell setup exports BS (Bambu Studio executable) and its runtime paths.
"""

import argparse
import itertools
import json
import math
import re
import tempfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import manifold3d as md
import numpy as np
import shapely as sh
import trimesh as tm

from design.components.hardware import screw, wire
from design.components.printing import bambu as bp
from design.components.printing.profiles import a1_petg
from design.core.geometry import mesh_of

from .. import plates as base
from ..model import COLORS, HALF, rr
from ..plates import Plate
from ..rings import plates as legacy
from ..rings.plate_figure import plot
from . import cam, grip

DEFAULT = base.DEFAULT / "direct"
PLATES = (
    Plate("D01-frame", "white", ((1,),), brim=6, slow=True),
    Plate("D02-grip", "black", ((2, 5),), brim=4, support=True),
    Plate("D03-guide", "blue", ((3,),), brim=3, slow=True),
    Plate("D04-lobes", "blue", ((6, 6), (7, 7)), layer=0.1),
    Plate(
        "D05-bushings",
        "white",
        ((4,), (8,) * 4, (9,) * 4, (10,) * 4),
        layer=0.1,
        brim=3,
        slow=True,
    ),
    Plate("D06-caps", "black", ((11, 12),), layer=0.1),
)


def stripe(plate, parts, out):
    # Keep the entire numbered STL intact. Split at precisely 13 layers
    # for the two PETG volume assignments on one movable object.
    src, _, m = parts[3]
    body = md.Manifold(md.Mesh(m.vertices.astype("f4"), m.faces.astype("u4")))
    high, low = body.split_by_plane((0, 0, 1), 2.60)
    assert abs(low.volume() + high.volume() - body.volume()) < 0.001
    assert (low ^ high).volume() < 1e-6 and (body - (low + high)).volume() < 1e-5
    origin = np.r_[128.0 - m.bounds.mean(axis=0)[:2], -m.bounds[0, 2]]
    items = [
        (title, mesh_of(vol).apply_translation(origin))
        for title, vol in [("Blue rim", low), ("Black guide", high)]
    ]
    title = "B4-D03-guide-blue-black"
    name = src.stem.rsplit("_x", 1)[0] + "-1"
    cfg = base.settings(plate)
    two = a1_petg()
    for k, value in two.items():
        if isinstance(value, list) and len(value) == 2 and len(cfg[k]) == 1:
            cfg[k] = cfg[k] * 2 if cfg[k][0] != value[0] else value
    for key in ("inherits_group", "different_settings_to_system"):
        cfg[key].insert(-1, two[key][-2])
    cfg.update(
        filament_colour=[COLORS["blue"], COLORS["black"]],
        default_filament_colour=[COLORS["blue"], COLORS["black"]],
        extruder_colour=[COLORS["blue"]],
        flush_volumes_matrix=["0", "183", "440", "0"],
    )
    files = bp.project_files([(title, COLORS["blue"], items)], title, profile=cfg)
    core = bp.CORE
    ET.register_namespace("", core[1:-1])
    model = ET.fromstring(files[bp.MODEL])
    model.set("xmlns:BambuStudio", "http://schemas.bambulab.com/package/2021")
    model.find(
        f"{core}metadata[@name='Description']"
    ).text = "One guide. First 13 layers in blue PETG, then black PETG. Souvenir only. Never use for climbing."
    resources = model.find(core + "resources")
    bases = resources.find(core + "basematerials")
    bases.find(core + "base").set("name", "Blue rim")
    ET.SubElement(
        bases, core + "base", name="Black guide", displaycolor=COLORS["black"] + "FF"
    )
    leaves = []
    for obj in resources.findall(core + "object"):
        if obj.find(core + "mesh") is None:
            resources.remove(obj)
        else:
            leaves.append(obj)
    parent = ET.SubElement(resources, core + "object", id="7", type="model", name=name)
    components = ET.SubElement(parent, core + "components")
    build = model.find(core + "build")
    build.clear()
    center = np.r_[128.0, 128.0, m.extents[2] / 2]
    ET.SubElement(build, core + "item", objectid="7", transform=bp.translation(center))
    meta = ET.Element("config")
    parent = ET.SubElement(meta, "object", id="7")
    bp.metadata(parent, name=name, extruder=1)
    for slot, ((label, mesh), leaf) in enumerate(zip(items, leaves, strict=True), 1):
        leaf.set("pindex", str(slot - 1))
        ET.SubElement(
            components,
            core + "component",
            objectid=leaf.get("id"),
            transform=bp.translation(mesh.bounds.mean(0) - center),
        )
        volume = ET.SubElement(parent, "part", id=leaf.get("id"), subtype="normal_part")
        bp.metadata(volume, name=label, extruder=slot)
    bed = ET.SubElement(meta, "plate")
    bp.metadata(bed, plater_id=1, plater_name=title, locked="false")
    bp.metadata(
        ET.SubElement(bed, "model_instance"), object_id=7, instance_id=0, identify_id=1
    )
    files[bp.MODEL] = ET.tostring(model, encoding="utf-8", xml_declaration=True)
    files[bp.MODEL_SETTINGS] = ET.tostring(meta, encoding="utf-8", xml_declaration=True)
    dest = out / (title + ".3mf")
    bp.archive(dest, files)
    check_stripe(dest, items)
    obj = {
        "stl": src.name,
        "object": name,
        "center": [128.0, 128.0],
        "height_mm": round(m.extents[2], 4),
        "faces": sum(len(mm.faces) for _, mm in items),
        "source_sha256": sha256(src.read_bytes()).hexdigest(),
    }
    return {
        "file": dest.name,
        "color": "blue",
        "spools": ["blue", "black"],
        "objects": [obj],
        "sha256": sha256(dest.read_bytes()).hexdigest(),
        "minimum_box_gap_mm": None,
        "layer_mm": plate.layer,
        "brim_mm": plate.brim,
        "supports": False,
    }


def check_stripe(path, items):
    # Reload both closed meshes and the local transforms of their shared
    # parent. Verify all faces and coordinates, and the spool assignments.
    core = bp.CORE
    with ZipFile(path) as archive:
        assert archive.testzip() is None and not any(
            "gcode" in n.lower() for n in archive.namelist()
        )
        model = ET.fromstring(archive.read(bp.MODEL))
        meta = ET.fromstring(archive.read(bp.MODEL_SETTINGS))
        profile = json.loads(archive.read(bp.SETTINGS))
    assert profile["filament_colour"] == [COLORS["blue"], COLORS["black"]]
    assert profile["filament_type"] == ["PETG", "PETG"]
    [root] = model.findall(f"{core}build/{core}item")
    [settings] = meta.findall("object")
    assert (
        root.get("objectid")
        == settings.get("id")
        == bp.values(meta.find("plate/model_instance"))["object_id"]
    )
    objects = {o.get("id"): o for o in model.findall(f"{core}resources/{core}object")}
    children = objects[root.get("objectid")].findall(
        f"{core}components/{core}component"
    )

    def translate(e):
        mat = np.fromstring(e.get("transform"), sep=" ")
        assert np.array_equal(mat[:9], np.eye(3).ravel())
        return mat[9:]

    for i, ((name, mesh), child, vol) in enumerate(
        zip(items, children, settings.findall("part"), strict=True)
    ):
        leaf = objects[child.get("objectid")]
        assert leaf.get("id") == vol.get("id") and bp.values(vol)["name"] == name
        assert int(leaf.get("pindex")) == i and int(bp.values(vol)["extruder"]) == i + 1
        pts = np.array(
            [
                [float(v.get(k)) for k in "xyz"]
                for v in leaf.find(f"{core}mesh/{core}vertices")
            ]
        )
        tri = np.array(
            [
                [int(t.get(k)) for k in ("v1", "v2", "v3")]
                for t in leaf.find(f"{core}mesh/{core}triangles")
            ]
        )
        assert np.array_equal(tri, mesh.faces)
        assert np.allclose(
            pts + translate(root) + translate(child), mesh.vertices, atol=2e-6, rtol=0
        )
        assert abs(mesh.bounds[1 - i, 2] - 2.60) < 0.00001


def generate(plate, parts, out):
    if plate.rows == ((3,),):
        return stripe(plate, parts, out)
    job = base.generate(plate, parts, out)
    if not plate.support:
        return job
    # Automatic support works well on the wings. It also tries to fill the
    # small crimp seats. Block support only around those two shallow recesses.
    dest = out / job["file"]
    with ZipFile(dest) as archive:
        files = {name: archive.read(name) for name in archive.namelist()}
    core = bp.CORE
    ET.register_namespace("", core[1:-1])
    model = ET.fromstring(files[bp.MODEL])
    model.set("xmlns:BambuStudio", "http://schemas.bambulab.com/package/2021")
    [obj] = [
        o
        for o in model.findall(f"{core}resources/{core}object")
        if o.get("name").startswith("05_") and o.find(core + "mesh") is not None
    ]
    mesh = parts[5][2]
    rel = mesh.triangles_center - mesh.bounds.mean(axis=0)
    mask = (
        (mesh.triangles_center[:, 2] < 2.0)
        & (abs(rel[:, 1]) < 8.0)
        & (abs(rel[:, 0]) < 5.0)
        & (mesh.face_normals[:, 2] < -0.3)
    )
    assert np.count_nonzero(mask) > 0
    for face, active in zip(obj.iter(core + "triangle"), mask, strict=True):
        if active:
            face.set("paint_supports", "8")
    job["trigger_blocked_faces"] = int(np.count_nonzero(mask))
    files[bp.MODEL] = ET.tostring(model, encoding="utf-8", xml_declaration=True)
    bp.archive(dest, files)
    placed = []
    exact = list(base.positions(plate, parts))
    for i, (n, x, y) in enumerate(exact):
        mesh = parts[n][2].copy()
        shift = np.r_[x, y, 0.0] - np.r_[mesh.bounds.mean(0)[:2], mesh.bounds[0, 2]]
        placed.append((job["objects"][i]["object"], mesh.apply_translation(shift)))
    base.validate_archive(dest, placed)
    job["sha256"] = sha256(dest.read_bytes()).hexdigest()
    return job


def controls(job, d):
    result = json.loads((d / "result.json").read_text())
    assert result["return_code"] == 0 and result["error_string"] == "Success."
    [data] = result["sliced_plates"]
    cfg = json.loads((d / "effective.json").read_text())
    assert cfg["printer_model"] == "Bambu Lab A1" and cfg["nozzle_diameter"] == ["0.4"]
    assert cfg["filament_type"][0] == "PETG"
    assert cfg["filament_colour"][0] == COLORS[job["color"]]
    assert (
        cfg["curr_bed_type"] == "Textured PEI Plate"
        and cfg["print_sequence"] == "by layer"
    )
    assert float(cfg["layer_height"]) == job["layer_mm"]
    assert float(cfg["brim_width"]) == job["brim_mm"]
    assert (cfg["enable_support"] == "1") == job["supports"]
    spools = job.get("spools", [job["color"]])
    assert cfg["filament_colour"][: len(spools)] == [COLORS[c] for c in spools]
    assert cfg["filament_type"][: len(spools)] == ["PETG"] * len(spools)
    assert [f["id"] for f in data["filaments"]] == list(range(1, len(spools) + 1))
    assert data["filament_change_times"] == len(spools) - 1
    job["filament_changes"] = data["filament_change_times"]
    job["spool_grams"] = {
        k: round(f["total_used_g"], 4)
        for k, f in zip(spools, data["filaments"], strict=True)
    }
    assert not data["warning_message"], (job["file"], data["warning_message"])
    for source, printed in zip(job["objects"], data["objects"], strict=True):
        assert (
            source["object"] == printed["name"]
            and source["faces"] == printed["triangle_count"]
        )
    gcode = d / "plate_1.gcode"
    with gcode.open() as stream:
        header = "".join(itertools.islice(stream, 15))
    heights = re.search(r"; (?:object max height|max_z_height): ([0-9.,]+)", header)[
        1
    ].split(",")
    for source, h in zip(job["objects"], heights, strict=True):
        source["toolpath_height_mm"] = float(h)
        assert abs(source["height_mm"] - float(h)) <= 0.011, (source["object"], h)
    if len(spools) > 1:
        # T1 must appear only once, before the black fourteenth layer.
        tools = []
        z = 0.0
        with gcode.open() as stream:
            for line in stream:
                if line.startswith("; Z_HEIGHT: "):
                    z = float(line.split()[-1])
                if z > 0 and re.fullmatch(r"T[01]\s*", line):
                    tools.append((line.strip(), z))
        assert tools == [("T1", 2.8)], tools
        job["first_black_layer"] = 14
        job["blue_height_mm"] = 2.60
    rows = list(base.paths(gcode))
    mass = Counter()
    first = []
    for z, k, w, a, b, e in rows:
        mass[k] += e * math.pi * (1.75 / 2) ** 2 * 1.25 / 1000
        if z <= 0.201:
            first.append((k, w, a, b))
    brim = mass["Brim"]
    support = sum(v for k, v in mass.items() if k.startswith("Support"))
    assert first and mass["Outer wall"] and (brim > 0) == (job["brim_mm"] > 0)
    assert (support > 0) == job["supports"], (job["file"], support)
    job.update(
        seconds=round(data["total_predication"], 3),
        grams=round(sum(f["total_used_g"] for f in data["filaments"]), 4),
        warnings=data["warning_message"],
        brim_g=round(brim, 4),
        support_g=round(support, 4),
        model_g=round(sum(mass.values()) - support - brim, 4),
    )
    return rows, first


def surface_distances(paths, points, support=False):
    """Shortest 3D distance from each probe to a model or support path.

    Model each extruded line as its nominal full-width XY round-ended strip
    swept over the actual layer interval. The samples measure geometric
    clearance only. Stringing, sag and print-size errors are not included.
    """
    keep = ~paths.model if support else paths.model
    if not np.any(keep):
        return np.full(len(points), np.inf)
    data = paths.q[keep]
    roof = data[:, 5]
    layers = np.unique(paths.z)
    bottom = np.r_[0.0, layers[:-1]][np.searchsorted(layers, roof)]
    starts = data[:, :2]
    delta = data[:, 2:4] - starts
    inv = 1 / np.maximum(1.0e-12, (delta**2).sum(axis=1))
    lower = np.minimum(starts, data[:, 2:4]) - data[:, 4:5] / 2
    upper = np.maximum(starts, data[:, 2:4]) + data[:, 4:5] / 2
    # Use a vertically sorted candidate interval at each station.
    order = np.argsort(roof)
    sorted_z = roof[order]
    max_step = max(np.diff(np.r_[0.0, layers]))
    result = []
    for q in points:
        z = q[2]
        ids = order[
            sorted_z.searchsorted(z - 2) : sorted_z.searchsorted(z + max_step + 2)
        ]
        ids = ids[np.all((lower[ids] <= q[:2] + 2) & (upper[ids] >= q[:2] - 2), axis=1)]
        if not len(ids):
            result.append(2.0)
            continue
        off = q[:2] - starts[ids]
        t = np.clip((off * delta[ids]).sum(1) * inv[ids], 0, 1)
        radial = np.maximum(
            0.0,
            np.linalg.norm(off - t[:, None] * delta[ids], axis=1) - data[ids, 4] * 0.5,
        )
        dz = np.maximum(np.maximum(bottom[ids] - z, z - roof[ids]), 0)
        result.append(np.minimum(2.0, np.hypot(radial, dz).min()))
    return np.array(result)


def resample(nodes, step=0.1):
    # Retain every CAD vertex, with at most step mm between adjacent probes.
    runs = np.diff(nodes, axis=0)
    points = [
        np.linspace(
            a, a + d, max(1, math.ceil(np.linalg.norm(d) / step)), endpoint=False
        )
        for a, d in zip(nodes, runs, strict=False)
    ]
    return np.vstack([*points, nodes[-1]])


def bed_points(points, part, center):
    """Apply the same ordered rotation as Manifold.rotate and base.generate."""
    from scipy.spatial.transform import Rotation

    bounds = np.array(part.solid.rotate(part.bed).bounding_box()).reshape(2, 3)
    xyz = Rotation.from_euler("xyz", part.bed, degrees=True).apply(points)
    return xyz + np.array([*center, 0]) - np.r_[bounds.mean(axis=0)[:2], bounds[0, 2]]


def profile_checks(paths, mesh, x, y):
    solid = md.Manifold(
        md.Mesh(np.array(mesh.vertices, "f4"), np.array(mesh.faces, "u4"))
    )
    probes = list(legacy.open_profiles(mesh, solid))
    openings = []
    for dx, dy, radius, shape in probes:
        if radius > 6.8:
            continue
        d = paths.distances(x + dx, y + dy)
        clear = 2 * float(min(d[paths.model]))
        bound = paths.model & (d < radius + 0.23)
        obstruction = (~paths.model) & (d < radius - 0.10)
        if np.any(bound) and np.any(obstruction):
            assert paths.z[obstruction].max() < paths.z[bound].min() - 0.05, (
                dx,
                dy,
                clear,
            )
        openings.append([round(v, 4) for v in [dx, dy, 2 * radius, clear]])
    return round(float(solid.slice(0.10).area()), 3), openings


def verify_rail(paths, x, y, layer, top):
    """Check horizontal axle and retaining holes and the vertical sliding core."""
    screws = [
        legacy.horizontal_clearance(paths, x + s * HALF, 4.8, layer) for s in [-1, 1]
    ]
    assert min(screws) > screw.THREAD
    dowel = legacy.horizontal_clearance(paths, y, 110.0 + 4.8, layer, 1)
    assert dowel > 2.48, dowel
    axis = []
    for height in [20.0, 50.0, 80.0, 100.0, top - 2]:
        q = paths.q[paths.layer(paths.z[np.argmin(abs(paths.z - height))])]
        sizes = np.max(q[:, :2] + q[:, 4:5] / 2, axis=0) - np.min(
            q[:, :2] - q[:, 4:5] / 2, axis=0
        )
        assert np.allclose(sizes, [5.0, 5.8], atol=0.08), sizes
        axis.append(sizes)
    return {
        "axle_screw_bore_mm": round(min(screws), 4),
        "rail_pin_opening_mm": round(dowel, 4),
        "rail_sampling_width_depth_mm": np.round(axis, 4).tolist(),
    }


def rail_shape():
    return rr(5.0, 5.8, 2.05)


def verify_thumb(paths, x, y, mesh, layer):
    # The thumb prints with -X on the bed. Project every 0.2 mm chord of
    # the rounded rail into its socket at the corresponding print height.
    support_segments = int(
        np.count_nonzero(paths.support & (paths.q[:, 0] < x + mesh.extents[0] / 2 + 2))
    )
    assert support_segments == 0
    mouth = y + mesh.extents[1] / 2
    spindle = rail_shape()
    margins = []
    for z in np.unique(paths.z):
        hi = z + grip.BACK
        chord = sh.box(hi - layer, -8, hi, 8) & spindle
        if chord.is_empty:
            continue
        half = chord.bounds[-1]
        # Stop the gauge short of the end wall and extend it past the mouth.
        gauge = sh.box(x - half, mouth - 16.5, x + half, mouth + 2.0)
        distance = paths.clearance(gauge, paths.layer(z))
        if distance is not None:
            margins.append(distance)
    assert len(margins) >= 25 and min(margins) > 0.08, margins
    pin_y = mouth + grip.STOP - grip.CROSS
    pin = 2 * paths.radius(x, pin_y)
    head = 2 * paths.radius(x, pin_y, paths.model & (paths.z > 11.81))
    assert pin > 2.48 and head > 4.70, (pin, head)
    depths = []
    for u, v in [(-2.14, -2.07), (0, 2.3), (1.65, 1.4), (0.3, 0.06), (0, -2.25)]:
        d = paths.distances(x + u, mouth - 20.1 + v)
        assert min(d[paths.layer(9.8)]) < 0.1
        depths.append(min(d[paths.model & (paths.z > 9.81)]))
    assert min(depths) > 0.28, depths
    return {
        "thumb_support_segments": support_segments,
        "thumb_socket_min_gap_mm": round(min(margins), 4),
        "thumb_pin_clear_diameter_mm": round(float(pin), 4),
        "thumb_counterbore_clear_diameter_mm": round(float(head), 4),
        "size_mark_min_stroke_clearance_mm": round(float(min(depths)), 4),
    }


def verify_slider(paths, x, y):
    # A single projected gauge tests every layer of the moving bore.
    gauge = sh.affinity.translate(rail_shape(), x, y)
    model = paths.clearance(gauge)
    removable = paths.clearance(gauge, ~paths.model)
    assert model > 0.10 and (removable is None or removable > 0.04), (model, removable)
    return {
        "rail_margin_mm": round(model, 4),
        "rail_to_brim_or_support_mm": round(removable, 4)
        if removable is not None
        else None,
    }


def verify_trigger(paths, x, y):
    depths = [
        paths.radius(x + 9.36, y + u, paths.model & (abs(paths.z - (5.90 + v)) < 0.17))
        for u, v in [(-3.32, -0.55), (-0.97, 0.0), (3.31, -0.70)]
    ]
    assert min(depths) > 0.25, depths
    # Confirm both the recess and an intact patch inside the letter O.
    assert paths.radius(x + 9.36, y, paths.layer(6.0)) < 0.1
    seat = 2 * paths.radius(x, y, paths.model & (paths.z > 12.01))
    assert seat > 16.8, seat
    return {
        "toy_minimum_stroke_clearance_mm": round(float(min(depths)), 4),
        "sleeve_seat_bore_mm": round(float(seat), 4),
    }


def verify_guide(paths, x, y):
    """Check the free barrel, keyed tip and thin walls beside the wire bores."""
    z0 = cam.TOP - cam.ENTRY
    free = paths.model & (paths.z > z0 + 1.55) & (paths.z < cam.BAR - cam.ENTRY + 0.01)
    q = paths.q[free]

    def reach(data):
        return max(
            np.max(np.linalg.norm(data[:, i : i + 2] - [x, y], axis=1) + data[:, 4] / 2)
            for i in [0, 2]
        )

    jacket = reach(q)
    key = paths.q[paths.model & (paths.z > cam.BAR - cam.ENTRY + 0.05)]
    width = max(np.max(abs(key[:, i] - x) + key[:, 4] / 2) for i in [0, 2]) * 2
    radius = reach(key)
    mask = paths.model & (paths.z > z0 + 0.05) & (paths.z < z0 + 1.36)
    pocket = 2 * paths.radius(
        x, y, mask & (np.linalg.norm(paths.q[:, :2] - [x, y], axis=1) > 7.5)
    )
    assert jacket < 5.90 and width < 10.34 and radius < 5.90 and pocket > 16.8
    # The shortest wall is radial, between a 45-degree bore and the
    # outside of the liner. Probe it at three angles for each of four leads.
    mid = (cam.BARREL / 2 + cam.LANE * np.sqrt(2) + cam.PASSAGE / 2) / 2
    angles = np.radians(
        np.arange(45, 360, 90)[:, None] + np.array([-3.0, 0.0, 3.0])[None, :]
    ).ravel()
    points = np.array([x, y]) + mid * np.c_[np.cos(angles), np.sin(angles)]
    spans = []
    for h in np.unique(q[:, 5]):
        rows = q[q[:, 5] == h]
        delta = rows[:, 2:4] - rows[:, :2]
        off = points[:, None, :] - rows[None, :, :2]
        t = (off * delta[None, :, :]).sum(2) / np.maximum(1e-10, (delta**2).sum(1))
        dist = (
            np.linalg.norm(off - t.clip(0, 1)[:, :, None] * delta, axis=2)
            - rows[None, :, 4] / 2
        )
        widths = rows[np.argmin(dist, axis=1), 4]
        spans.append([dist.min(1).max(), widths.min(), widths.max()])
    spans = np.array(spans)
    assert len(spans) > 100 and spans[:, 0].max() < 0.0
    return {
        "sleeve_seat_bore_mm": round(float(pocket), 4),
        "free_liner_max_radius_mm": round(float(jacket), 4),
        "spigot_max_width_mm": round(float(width), 4),
        "spigot_max_radius_mm": round(float(radius), 4),
        "liner_wall_layers": len(spans),
        "liner_wall_probes": len(spans) * len(points),
        "liner_wall_bead_width_mm": np.round(
            [spans[:, 1].min(), spans[:, 2].max()], 4
        ).tolist(),
    }


def verify_splices(paths, x, y):
    key = sh.affinity.translate(cam.key(), x, y)
    height = cam.BASE - cam.BAR - cam.KEY_DEPTH
    margin = paths.clearance(key, paths.model & (paths.z > height + 0.01))
    assert margin > 0.08, margin
    # Project the largest compressed tube only where it enters the pocket.
    # A tube that just touches the roof is acceptable at the design station.
    diameter, length = wire.ENVELOPE
    reach = cam.SPLICE - cam.BASE
    half = math.sqrt((diameter / 2) ** 2 - reach**2)
    margins = []
    bridges = []
    depths = []
    for sign in (-1, 1):
        u = y + sign * cam.SPLICE_Z
        gauge = sh.box(x - length / 2, u - half, x + length / 2, u + half)
        first_roof = min(paths.z[paths.model & sh.intersects(paths.lines, gauge)])
        depth = max(paths.z[paths.z < first_roof - 0.01])
        material = paths.model & (paths.z <= depth + 0.01)
        margins.append(paths.clearance(gauge, material))
        assert paths.clearance(gauge, ~paths.model) > 0.05
        bridges.append(
            int(
                np.count_nonzero(
                    sh.intersects(
                        paths.lines[paths.bridge & paths.layer(first_roof)], gauge
                    )
                )
            )
        )
        depths.append(depth)
    assert (
        min(depths) + reach >= diameter / 2 - 0.0001
        and min(margins) > 0.08
        and min(bridges) > 0
    ), (depths, margins, bridges)
    return {
        "spigot_socket_margin_mm": round(margin, 4),
        "splice_pocket_depth_mm": np.round(depths, 4).tolist(),
        "splice_pocket_side_margin_mm": round(min(margins), 4),
        "splice_roof_bridge_segments": bridges,
        "splice_pocket_roof_margin_mm": round(
            float(min(depths) + reach - diameter / 2), 4
        ),
    }


def verify_leads(paths, job, n, x, y):
    """Track the complete wire bends and straight runs through printed layers."""
    part = next(v for k, v in cam.designs().items() if int(k[:2]) == n)
    top = part.solid.rotate(part.bed).bounding_box()[5]
    bottom = part.solid.rotate(part.bed).bounding_box()[2]
    # 03 prints nose down. 05 prints finger-bar underside down.
    flip = 1 if n == 3 else -1
    stations = [34.0, 54.0] if n == 3 else [76.0]
    curves = []
    gaps = []
    interior = []
    extra = []
    count = 0
    step = 0.10
    for side, sign in itertools.product((-1, 1), repeat=2):
        nodes = cam.lead(0, side, sign)[0]
        points = bed_points(resample(nodes, step), part, (x, y))
        points = points[(points[:, 2] > -1.25) & (points[:, 2] < top - bottom + 1.25)]
        gaps_mm = surface_distances(paths, points) - wire.WIRE / 2
        removable_gap = surface_distances(paths, points, support=True) - wire.WIRE / 2
        inside = (points[:, 2] >= 0) & (points[:, 2] <= top - bottom)
        assert min(gaps_mm) > 0.05 and min(removable_gap) > 0.05, (
            n,
            side,
            sign,
            min(gaps_mm),
            min(removable_gap),
        )
        gaps.append(min(gaps_mm))
        interior.append(min(gaps_mm[inside]))
        extra.append(min(removable_gap))
        count += len(points)
        curves.append(points)
    # Store selected layers in a consistent view down the assembled stem.
    sections = job.setdefault("_wires", [])
    for station in stations:
        target = station - cam.ENTRY if n == 3 else cam.BASE - station
        roof = np.unique(paths.z)
        z = roof[np.argmin(abs(roof - target))]
        mid_z = (z + max(roof[roof < z])) / 2
        location = cam.ENTRY + mid_z if n == 3 else cam.BASE - mid_z
        points = []
        for curve in curves:
            path = curve[::flip]
            pts = np.array([np.interp(mid_z, path[:, 2], path[:, i]) for i in (0, 1)])
            points.append((pts - [x, y]) * [1, flip])
        q = paths.q[paths.layer(z)]
        rows = q[np.linalg.norm(q[:, :2] - [x, y], axis=1) < 24]
        edges = (rows[:, :4].reshape((-1, 2, 2)) - [x, y]) * [1, flip]
        sections.append((location, edges, rows[:, 4], np.array(points)))
    return {
        "wire_count": len(curves),
        "probe_count": count,
        "probe_spacing_max_mm": step,
        "wire_min_gap_by_lead_mm": np.round(gaps, 4).tolist(),
        "wire_min_gap_within_print_height_mm": round(float(min(interior)), 4),
        "wire_min_gap_including_tails_mm": round(float(min(gaps)), 4),
        "wire_to_brim_or_support_mm": round(float(min(extra)), 4),
    }


def wire_figure(out, jobs):
    """Show the actual extrusion widths and registered wire locations in each part."""
    from matplotlib.collections import LineCollection
    from matplotlib.figure import Figure
    from matplotlib.patches import Circle, Polygon

    colors = ["#007c71", "#ae355b", "#1558b2", "#b95a0d"]
    navy = "#172C43"
    gray = "#486071"
    paper = "#F8F9F6"
    cuts = sorted(
        [view for job in jobs for view in job.get("_wires", [])], key=lambda a: a[0]
    )
    fig = Figure(figsize=(13.2, 6.6), facecolor=paper)
    fig.text(
        0.042,
        0.905,
        "Four cables through the stem",
        fontsize=23,
        color=navy,
        weight="bold",
    )
    fig.text(
        0.043,
        0.843,
        "Bambu Studio toolpaths    /    The colored dots locate the 0.61 mm cables. The pale gray outline shows the fixed rail.",
        fontsize=11,
        color=gray,
    )
    for i, (station, segments, widths, points) in enumerate(cuts):
        left = 0.042 + i * 0.318
        titles = ["03    Nose", "03    Inside the spiral", "05    Through the trigger"]
        fig.text(left, 0.746, titles[i], fontsize=14, color=navy, weight="bold")
        fig.text(
            left, 0.696, f"{station:.1f} mm from axle center", fontsize=10, color=gray
        )
        ax = fig.add_axes([left, 0.215, 0.284, 0.445], facecolor="none")
        half = [14.0, 6.80, 10.9][i]
        ax.set(xlim=(-half, half), ylim=(-half, half))
        ax.set_aspect("equal")
        ax.set_axis_off()
        scale = fig.get_figheight() * 0.445 / (2 * half) * 72
        ax.add_collection(
            LineCollection(
                segments,
                linewidths=widths * scale,
                colors=["#406893", "#406893", "#364353"][i],
                capstyle="round",
            )
        )
        ax.add_patch(
            Polygon(
                np.asarray(cam.slide().exterior.coords),
                edgecolor="#8296A6",
                facecolor="#D6DFE4",
                lw=1.0,
            )
        )
        for p, color in zip(points, colors, strict=True):
            ax.add_patch(Circle(p, wire.WIRE / 2, fc=color, ec="none", zorder=3))
    jobs_by_n = {int(o["stl"][:2]): job for job in jobs for o in job["objects"]}
    guide = jobs_by_n[3]["checks"]
    trigger = jobs_by_n[5]["checks"]
    for i, line in enumerate(
        [
            f"Smallest wire gap    {guide['wire_min_gap_within_print_height_mm']:.2f} mm across 03",
            f"One outer bead    {guide['liner_wall_bead_width_mm'][0]:.2f}–{guide['liner_wall_bead_width_mm'][1]:.2f} mm",
            f"Smallest wire gap    {trigger['wire_min_gap_within_print_height_mm']:.2f} mm inside 05",
        ]
    ):
        fig.text(0.042 + 0.318 * i, 0.155, line, fontsize=10, weight="bold", color=navy)
    fig.text(
        0.042,
        0.074,
        "Each view has its own scale. Gaps use the full bead widths at sampled positions. Inspect the printed bends for strings and check return by hand.",
        fontsize=10,
        color=gray,
    )
    for suffix in ["png", "pdf"]:
        fig.savefig(out / f"cable-sections.{suffix}", dpi=160)


def inspect(job, d, root):
    # The lobe, paired seats, cap and unmodified pin use the Study 03 tests.
    if {int(o["stl"][:2]) for o in job["objects"]} <= {4, 6, 7, 8, 9, 10, 11, 12}:
        return legacy.inspect(job, d, root)
    rows, first = controls(job, d)
    checks = {}
    paths = legacy.Paths(rows)
    for obj in job["objects"]:
        n = int(obj["stl"][:2])
        x, y = obj["center"]
        mesh = tm.load_mesh(root / "stl" / obj["stl"])
        obj["bed_contacts_mm2"], obj["vertical_bores_mm"] = profile_checks(
            paths, mesh, x, y
        )
        if n == 2:
            checks.update(verify_thumb(paths, x, y, mesh, job["layer_mm"]))
        if n in (3, 5):
            checks.update(verify_slider(paths, x, y))
            checks.update(verify_leads(paths, job, n, x, y))
        if n == 3:
            checks.update(verify_guide(paths, x, y))
        if n == 5:
            checks.update(verify_trigger(paths, x, y))
            checks.update(verify_splices(paths, x, y))
        if n == 1:
            checks.update(verify_rail(paths, x, y, job["layer_mm"], obj["height_mm"]))
    job["checks"] = checks
    print(job["file"], job["seconds"], job["grams"], job["checks"], flush=True)
    return first


def trial(job, root, env):
    out = root / "plates"
    with tempfile.TemporaryDirectory(dir=out, prefix=".trial-") as scratch:
        d = Path(scratch)
        base.invoke(out / job["file"], d, env)
        return inspect(job, d, root)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", type=Path, default=DEFAULT)
    ap.add_argument(
        "--slice-env", type=Path, help="Local shell setup for trial slicing"
    )
    args = ap.parse_args()
    root = args.root.resolve()
    out = root / "plates"
    out.mkdir(parents=True, exist_ok=True)
    parts = legacy.inventory(root, PLATES)
    jobs = [generate(plate, parts, out) for plate in PLATES]
    total = {"objects": sum(len(j["objects"]) for j in jobs), "projects": len(jobs)}
    report = {
        "slicer": "Bambu Studio " + a1_petg()["version"],
        "machine": "Bambu A1 / 0.4 mm / textured PEI / PETG Basic",
        "mode": "Project checks only",
        "jobs": jobs,
        "total": total,
    }
    if args.slice_env:
        env = args.slice_env.resolve(strict=True)
        with ThreadPoolExecutor(max_workers=3) as workers:
            first = list(workers.map(lambda j: trial(j, root, env), jobs))
        plot(out, jobs)
        wire_figure(out, jobs)
        for j in jobs:
            j.pop("_section", None)
            j.pop("_wires", None)
        base.preview(out, jobs, first)
        total.update(
            seconds=round(sum(j["seconds"] for j in jobs), 3),
            grams=round(sum(j["grams"] for j in jobs), 4),
        )
        report["mode"] = "Offline trial slices"
    (out / "verification.json").write_text(json.dumps(report, indent=2) + "\n")
    print(total)


if __name__ == "__main__":
    main()
