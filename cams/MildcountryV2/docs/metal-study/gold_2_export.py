"""Export one complete Gold #2 kit, with both ink colors registered to their parts."""

import json
from io import BytesIO
from itertools import combinations
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import numpy as np
import trimesh
from shapely import MultiPoint

import blue_3_stem
import gold_2 as g

# isort: split
from cams.Toytem.src import bambu_project as bp

# One 256 mm bed. Each zone is one Studio assembly, made from several
# non-touching physical parts. The print order is important for the A1 rod.
# Values are physical part number -> (bed X, bed Y, rotation around bed Z).
ZONES = (
    (
        "Gold lobes",
        "Gold",
        {4: (166, 79, 0), 6: (166, 31, 0), 8: (220, 79, 0), 10: (220, 31, 0)},
    ),
    ("Black bridge", "Black", {2: (43, 235.5, 90)}),
    (
        "White hardware",
        "White",
        {
            5: (172, 182, 0),
            9: (216, 182, 0),
            7: (173, 200, 0),
            11: (215, 200, 0),
            12: (194, 219, 0),
            13: (194, 237, 0),
        },
    ),
    ("Two-color grip", "White", {1: (20, 73.5, 0), 3: (50, 76, 90)}),
)
# Rotating the bridge rotates the short roof spans too. The two split
# axles need the classic generator. Keep Arachne for the trigger inlay.
ZONE_SETTINGS = (
    {"enable_support": "0"},
    {"bridge_angle": "90"},
    {"wall_generator": "classic"},
    {"bridge_angle": "60", "brim_type": "outer_only", "brim_width": "6"},
)
SETTINGS = "Metadata/model_settings.config"
MODEL = "3D/3dmodel.model"
CORE = "{http://schemas.microsoft.com/3dmanufacturing/core/2015/02}"
SLOT = {name: i for i, name in enumerate(g.COLORS, 1)}


def profile():
    """Expand the saved A1 PETG Basic profile to three identical filament presets."""
    config = json.loads(blue_3_stem.settings())
    for k, v in config.items():
        # Paired machine speed limits and calibration points are not filament arrays.
        if (
            isinstance(v, list)
            and len(v) == 2
            and not k.startswith("machine_")
            and k != "start_end_points"
        ):
            v.append(v[-1])
    for key in ("inherits_group", "different_settings_to_system"):
        config[key].insert(-1, "")
    changes = {
        "enable_prime_tower": "0",
        "print_sequence": "by object",
        "flush_into_support": "0",
        "support_threshold_angle": "40",
        "brim_type": "no_brim",
        "wall_loops": "4",
        "support_on_build_plate_only": "1",
    }
    config.update(changes)
    overrides = set(config["different_settings_to_system"][0].split(";"))
    config["different_settings_to_system"][0] = ";".join(
        sorted(overrides | set(changes))
    )
    colors = list(g.COLORS.values())
    config.update(
        filament_self_index=["1", "2", "3"],
        filament_colour=colors,
        default_filament_colour=colors,
        extruder_colour=colors[:1],
        wipe_tower_x=["24"],
        wipe_tower_y=["181"],
        flush_volumes_matrix=["0", "576", "382", "121", "0", "272", "201", "570", "0"],
    )
    assert config["filament_type"] == ["PETG"] * 3 and config["nozzle_diameter"] == [
        "0.4"
    ]
    return json.dumps(config, sort_keys=True, ensure_ascii=False)


def placed(number, x, y, rotation, *, g=g):
    """Use one transform for the full solid and every matching filament volume."""
    part = g.build()[number - 1]
    mat = np.eye(4)
    if np.linalg.det(part.matrix[:3, :3]) < 0:
        mat[0, 0] = -1
    if number == 1:  # Both badge faces vertical, long direction along bed Y.
        mat = trimesh.transformations.rotation_matrix(np.pi / 2, [0, 1, 0])
    elif number in (
        12,
        13,
    ):  # Keep the split and both flexing fingers in the layer plane.
        mat = trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0])
        mat = g.a.pose(a=90) @ mat
    mat = g.a.pose(a=rotation) @ mat
    full = g.mesh(part.solid).apply_transform(mat)
    offset = (
        np.array([x, y, 0]) - np.r_[full.bounds.mean(axis=0)[:2], full.bounds[0, 2]]
    )
    full.apply_translation(offset)
    mat[:3, 3] = offset
    pieces = [
        (label, color, g.mesh(solid).apply_transform(mat))
        for label, color, solid in g.materials(number)
    ]
    assert np.isclose(sum(m.volume for _, _, m in pieces), full.volume, atol=0.002)
    assert full.body_count == 1 and full.is_volume and abs(full.bounds[0, 2]) < 1e-5
    assert (full.bounds[0, :2] > 5).all() and (full.bounds[1, :2] < 253).all()
    return f"{number:02} {part.name}", full, pieces


def config_values(node):
    return {m.get("key"): m.get("value") for m in node.findall("metadata")}


def set_value(node, key, value):
    for entry in node.findall("metadata"):
        if entry.get("key") == key:
            entry.set("value", str(value))
            return
    bp._metadata(node, **{key: value})


def leaves(group):
    for name, _, volumes in group:
        for label, color, mesh in volumes:
            yield name[:2] + " " + label, color, mesh


def package(groups):
    """Keep every mesh separate, but slice each zone as one sequential object."""
    meshes = [(name, mesh) for group in groups for name, _, mesh in leaves(group)]
    with TemporaryDirectory() as td:
        template = Path(td) / "base.3mf"
        bp.write_project(template, [("Gold 2", g.COLORS["Black"], meshes)], g.TITLE)
        with ZipFile(template) as z:
            files = {k: z.read(k) for k in z.namelist()}
    ET.register_namespace("", CORE[1:-1])
    root = ET.fromstring(files[MODEL])
    root.set("xmlns:BambuStudio", "http://schemas.bambulab.com/package/2021")
    cfg = ET.fromstring(files[SETTINGS])
    settings = profile()
    root.find(f"{CORE}metadata[@name='Application']").text = (
        "BambuStudio-" + json.loads(settings)["version"]
    )
    root.find(f"{CORE}metadata[@name='Description']").text = (
        "One A1 plate. Print by object in zone order with the tall grip last. "
        "Keep groups together. Tabletop toy only. Never use for climbing or loads."
    )
    res = root.find(CORE + "resources")
    bases = res.find(CORE + "basematerials")
    bases.clear()
    bases.set("id", "1")
    for name, color in g.COLORS.items():
        ET.SubElement(bases, CORE + "base", name=name, displaycolor=color + "FF")
    build = root.find(CORE + "build")
    objects = {o.get("id"): o for o in res.findall(CORE + "object")}
    records = {n.get("id"): n for n in cfg.findall("object")}
    # Reuse the writer's centered vertices, replacing the per-volume build
    # transforms with translations relative to a common origin in each zone.
    rows = list(build)
    for row in rows:
        res.remove(objects[row.get("objectid")])
    rows = iter(rows)
    build.clear()
    cfg.clear()
    plate = ET.Element("plate")
    bp._metadata(plate, plater_id=1, plater_name="Gold 2 - four zones", locked="false")
    for n, ((title, default, coords), options, group) in enumerate(
        zip(ZONES, ZONE_SETTINGS, groups, strict=True), 1
    ):
        label = f"{n} - {title}"
        key = str(100 + n)
        origin = np.r_[np.mean(list(coords.values()), axis=0)[:2], 0.0]
        parent = ET.SubElement(res, CORE + "object", id=key, name=label, type="model")
        refs = ET.SubElement(parent, CORE + "components")
        ET.SubElement(build, CORE + "item", objectid=key, transform=translation(origin))
        record = ET.SubElement(cfg, "object", id=key)
        bp._metadata(record, name=label, extruder=SLOT[default], **options)
        for name, color, _ in leaves(group):
            row = next(rows)
            old = row.get("objectid")
            ref = objects[old].find(".//" + CORE + "component")
            leaf = objects[ref.get("objectid")]
            leaf.set("pindex", str(SLOT[color] - 1))
            part = records[old].find("part")
            assert leaf.get("name") == name
            set_value(part, "extruder", SLOT[color])
            if int(name[:2]) in (3, 5, 9):
                set_value(part, "enable_support", 0)
            center = np.fromstring(row.get("transform"), sep=" ")[-3:]
            ref.set("transform", translation(center - origin))
            refs.append(ref)
            record.append(part)
        bp._metadata(
            ET.SubElement(plate, "model_instance"),
            object_id=key,
            instance_id=0,
            identify_id=n,
        )
    assert next(rows, None) is None
    cfg.append(plate)
    files[MODEL] = ET.tostring(root, encoding="utf-8", xml_declaration=True)
    files[SETTINGS] = ET.tostring(cfg, encoding="utf-8", xml_declaration=True)
    files[bp.SETTINGS] = settings.encode()
    return files


def translation(xyz):
    return "1 0 0 0 1 0 0 0 1 " + " ".join(f"{v:.7f}" for v in xyz)


def archive(path, files):
    with ZipFile(path, "w") as z:
        for name, data in files.items():
            z.writestr(ZipInfo(name), data, compress_type=ZIP_DEFLATED)
    with ZipFile(path) as z:
        assert z.testzip() is None


def verify(groups):
    """Check ordered zones, every physical mesh, color and STL against the CAD."""
    with ZipFile(g.PROJECT) as z:
        root = ET.fromstring(z.read(MODEL))
        config = ET.fromstring(z.read(SETTINGS))
        cfg = json.loads(z.read(bp.SETTINGS))
    assert cfg["filament_colour"] == list(g.COLORS.values())
    assert cfg["print_sequence"] == "by object" and cfg["enable_prime_tower"] == "0"
    resources = {o.get("id"): o for o in root.findall(".//" + CORE + "object")}
    items = list(root.find(CORE + "build"))
    (sheet,) = config.findall("plate")
    links = sheet.findall("model_instance")
    assert len(items) == len(links) == len(groups) == 4
    recorded = []
    for row, meta, link, group, options in zip(
        items, config.findall("object"), links, groups, ZONE_SETTINGS, strict=True
    ):
        key = row.get("objectid")
        assert key == meta.get("id") == config_values(link)["object_id"]
        assert options.items() <= config_values(meta).items()
        center = np.fromstring(row.get("transform"), sep=" ")[-3:]
        refs = resources[key].find(CORE + "components")
        for ref, record, (name, color, mesh) in zip(
            refs, meta.findall("part"), leaves(group), strict=True
        ):
            entry = resources[ref.get("objectid")]
            assert entry.get("name") == name and record.get("id") == entry.get("id")
            assert (
                int(config_values(record)["extruder"])
                == SLOT[color]
                == int(entry.get("pindex")) + 1
            )
            offset = np.fromstring(ref.get("transform"), sep=" ")[-3:]
            vertices = np.array(
                [[float(v.get(k)) for k in "xyz"] for v in entry.iter(CORE + "vertex")]
            )
            faces = [
                [int(f.get(k)) for k in ("v1", "v2", "v3")]
                for f in entry.iter(CORE + "triangle")
            ]
            assert np.allclose(
                vertices + offset + center, mesh.vertices, atol=2e-6, rtol=0
            ), name
            assert np.array_equal(faces, mesh.faces)
            recorded.append(int(name[:2]))
    assert sorted(set(recorded)) == list(range(1, 14))
    with ZipFile(g.ARCHIVE) as stls:
        assert len(stls.namelist()) == 13
        for group in groups:
            for name, whole, _ in group:
                stl = trimesh.load_mesh(
                    BytesIO(stls.read(name + ".stl")), file_type="stl"
                )
                assert (
                    stl.is_volume
                    and stl.body_count == 1
                    and abs(stl.bounds[0, 2]) < 1e-5
                ), name
                assert np.allclose(stl.triangles, whole.triangles, atol=3e-5, rtol=0), (
                    name
                )
    print(
        "Verified 1 plate, 4 ordered zones, 13 physical parts and their registered colors."
    )


def layout():
    groups = [
        [placed(n, *xy) for n, xy in positions.items()] for _, _, positions in ZONES
    ]
    hulls = []
    for index, group in enumerate(groups):
        parts = [MultiPoint(body.vertices[:, :2]).convex_hull for _, body, _ in group]
        assert all(a.distance(b) > 4 for a, b in combinations(parts, 2))
        hulls.append(
            MultiPoint(np.vstack([p.exterior.coords for p in parts])).convex_hull
        )
        if index < 3:
            assert max(mesh.bounds[1, 2] for _, mesh, _ in group) < 25
    # Baseline geometric check. Also run the A1 slicer's collision checks
    # and inspect brim, support and tool-change travel after layout changes.
    gap = min(a.distance(b) for a, b in combinations(hulls, 2))
    assert gap > 73, gap
    print(f"Minimum spacing between model groups {gap:.2f} mm.")
    return groups


def export():
    groups = layout()
    loose = {
        name + ".stl": mesh.export(file_type="stl")
        for group in groups
        for name, mesh, _ in group
    }
    archive(g.PROJECT, package(groups))
    archive(g.ARCHIVE, dict(sorted(loose.items())))
    verify(groups)


if __name__ == "__main__":
    export()
