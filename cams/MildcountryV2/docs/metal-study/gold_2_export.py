"""Export one complete Gold #2 kit, with both ink colors registered to their parts."""

import json
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import numpy as np
import trimesh

import blue_3_stem
import gold_2 as g

# isort: split
from cams.Toytem.src import bambu_project as bp

# Numbers are the physical object IDs used in the assembly guide.
PLATES = (
    ("01 Grip - white and black", {1: (112, 128), 3: (179, 128)}),
    (
        "02 Head - white",
        {
            2: (126, 135),
            5: (81, 107),
            7: (81, 138),
            9: (171, 107),
            11: (171, 138),
            12: (82, 179),
            13: (174, 179),
        },
    ),
    ("03 Lobes - gold", {4: (95, 158), 6: (95, 98), 8: (161, 158), 10: (161, 98)}),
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
        "enable_prime_tower": "1",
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
        wipe_tower_x=["24"] * 3,
        wipe_tower_y=["181"] * 3,
        flush_volumes_matrix=["0", "576", "382", "121", "0", "272", "201", "570", "0"],
    )
    assert config["filament_type"] == ["PETG"] * 3 and config["nozzle_diameter"] == [
        "0.4"
    ]
    return json.dumps(config, sort_keys=True, ensure_ascii=False)


def placed(number, x, y):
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
    assert (full.bounds[0, :2] > 12).all() and (full.bounds[1, :2] < 244).all()
    return f"{number:02} {part.name}", full, pieces


def config_values(node):
    return {m.get("key"): m.get("value") for m in node.findall("metadata")}


def set_value(node, key, value):
    for entry in node.findall("metadata"):
        if entry.get("key") == key:
            entry.set("value", str(value))
            return
    bp._metadata(node, **{key: value})


def package(plates):
    """Group registered volumes into 13 objects, keeping Studio's plate metadata."""
    leaves = []
    for (title, _), parts, color in zip(PLATES, plates, g.COLORS.values(), strict=True):
        leaves.append(
            (
                title,
                color,
                [(label, mesh) for _, _, vols in parts for label, _, mesh in vols],
            )
        )
    with TemporaryDirectory() as td:
        template = Path(td) / "base.3mf"
        bp.write_project(template, leaves, g.TITLE)
        with ZipFile(template) as z:
            files = {k: z.read(k) for k in z.namelist()}
    ET.register_namespace("", CORE[1:-1])
    root = ET.fromstring(files[MODEL])
    # Keep the prefix declared even though Studio uses it only in metadata values.
    root.set("xmlns:BambuStudio", "http://schemas.bambulab.com/package/2021")
    cfg = ET.fromstring(files[SETTINGS])
    settings = profile()
    version = json.loads(settings)["version"]
    root.find(f"{CORE}metadata[@name='Application']").text = "BambuStudio-" + version
    root.find(
        f"{CORE}metadata[@name='Description']"
    ).text = "One complete tabletop toy. Keep multipart objects together. Never use for climbing or loads."
    res = root.find(CORE + "resources")
    for base, name in zip(res.findall(".//" + CORE + "base"), SLOT, strict=True):
        base.set("name", name)
    objects = {o.get("id"): o for o in res.findall(CORE + "object")}
    build = root.find(CORE + "build")
    items = {i.get("objectid"): i for i in build}
    meta = {n.get("id"): n for n in cfg.findall("object")}
    for plate, parts in zip(cfg.findall("plate"), plates, strict=True):
        instances = iter(list(plate.findall("model_instance")))
        for name, _, volumes in parts:
            for j, (label, color, _) in enumerate(volumes):
                link = next(instances)
                key = config_values(link)["object_id"]
                obj = objects[key]
                info = meta[key]
                row = items[key]
                center = np.fromstring(row.get("transform"), sep=" ")[-3:]
                ref = obj.find(".//" + CORE + "component")
                leaf = objects[ref.get("objectid")]
                leaf.set("pindex", str(SLOT[color] - 1))
                piece = info.find("part")
                set_value(piece, "extruder", SLOT[color])
                if not j:
                    parent, record, origin = obj, info, center
                    parent.set("name", name)
                    set_value(record, "name", name)
                    set_value(record, "extruder", SLOT[color])
                    if name.startswith(("12 ", "13 ")):
                        # Arachne generates a sub-nozzle line at a split tip on the A1.
                        set_value(record, "wall_generator", "classic")
                    if name.startswith("02 "):
                        # Span the driver tunnel across its narrow roof.
                        set_value(record, "bridge_angle", "180")
                    if name.startswith("01 "):
                        # Diagonals cross both the axial bore and rear nut slot.
                        set_value(record, "bridge_angle", "60")
                        set_value(record, "brim_type", "outer_only")
                        set_value(record, "brim_width", "6")
                    if name.endswith(("lobe", "spacer")) or name.startswith("03 "):
                        set_value(record, "enable_support", "0")
                    continue
                ref.set(
                    "transform",
                    "1 0 0 0 1 0 0 0 1 "
                    + " ".join(f"{v:.7f}" for v in center - origin),
                )
                parent.find(CORE + "components").append(ref)
                record.append(piece)
                res.remove(obj)
                build.remove(row)
                cfg.remove(info)
                plate.remove(link)
            assert name[:2].isnumeric()
        assert next(instances, None) is None
    files[MODEL] = ET.tostring(root, encoding="utf-8", xml_declaration=True)
    files[SETTINGS] = ET.tostring(cfg, encoding="utf-8", xml_declaration=True)
    files[bp.SETTINGS] = settings.encode()
    return files


def archive(path, files):
    with ZipFile(path, "w") as z:
        for name, data in files.items():
            z.writestr(ZipInfo(name), data, compress_type=ZIP_DEFLATED)
    with ZipFile(path) as z:
        assert z.testzip() is None


def verify(plates):
    """Read back build and component offsets, triangle topology and filament assignments."""
    with ZipFile(g.PROJECT) as z:
        root = ET.fromstring(z.read(MODEL))
        config = ET.fromstring(z.read(SETTINGS))
        assert json.loads(z.read(bp.SETTINGS))["filament_colour"] == list(
            g.COLORS.values()
        )
    resources = {o.get("id"): o for o in root.findall(".//" + CORE + "object")}
    items = {i.get("objectid"): i for i in root.find(CORE + "build")}
    meta = {n.get("id"): n for n in config.findall("object")}
    assert len(items) == len(meta) == 13
    with ZipFile(g.ARCHIVE) as stls:
        for sheet, parts, origin in zip(
            config.findall("plate"), plates, bp.ORIGINS, strict=True
        ):
            for link, (name, whole, volumes) in zip(
                sheet.findall("model_instance"), parts, strict=True
            ):
                key = config_values(link)["object_id"]
                obj = resources[key]
                assert obj.get("name") == config_values(meta[key])["name"] == name
                center = np.fromstring(items[key].get("transform"), sep=" ")[-3:] - [
                    *origin,
                    0,
                ]
                for ref, record, (label, color, mesh) in zip(
                    obj.find(CORE + "components"),
                    meta[key].findall("part"),
                    volumes,
                    strict=True,
                ):
                    entry = resources[ref.get("objectid")]
                    assert entry.get("name") == label and record.get("id") == entry.get(
                        "id"
                    )
                    assert (
                        int(config_values(record)["extruder"])
                        == SLOT[color]
                        == int(entry.get("pindex")) + 1
                    )
                    offset = np.fromstring(ref.get("transform", "0 0 0"), sep=" ")[-3:]
                    vertices = np.array(
                        [
                            [float(v.get(k)) for k in "xyz"]
                            for v in entry.iter(CORE + "vertex")
                        ]
                    )
                    faces = [
                        [int(f.get(k)) for k in ("v1", "v2", "v3")]
                        for f in entry.iter(CORE + "triangle")
                    ]
                    assert np.allclose(
                        vertices + offset + center, mesh.vertices, atol=2e-6, rtol=0
                    ), name
                    assert np.array_equal(faces, mesh.faces)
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
        "Verified 13 print objects, all material registrations and 13 single-body STLs."
    )


def export():
    plates = [
        [placed(n, *xy) for n, xy in positions.items()] for _, positions in PLATES
    ]
    loose = {}
    for parts in plates:
        for i, (name, mesh, _) in enumerate(parts):
            for _, other, _ in parts[:i]:
                assert np.any(
                    np.maximum(mesh.bounds[0], other.bounds[0])
                    - np.minimum(mesh.bounds[1], other.bounds[1])
                    > 10
                )
            loose[name + ".stl"] = mesh.export(file_type="stl")
    archive(g.PROJECT, package(plates))
    archive(g.ARCHIVE, dict(sorted(loose.items())))
    verify(plates)


if __name__ == "__main__":
    export()
