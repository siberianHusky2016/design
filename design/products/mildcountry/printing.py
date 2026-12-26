"""A1 plate placement and deterministic print bundles for the three cam sizes.

Gold keeps its original V2.3 layout and names. All sizes have one project per
kit and a separate, by-color project with the two-color trigger on plate 4.
Only Gold has a known V2.2 build from which to reuse five parts.
"""

import json
from io import BytesIO
from itertools import combinations
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import numpy as np
import trimesh
from shapely import MultiPoint

from design.components.printing import bambu as bp
from design.components.printing.bambu import (
    CORE,
    MODEL,
    MODEL_SETTINGS,
    archive,
    translation,
)
from design.components.printing.profiles import a1_petg, add_third_slot
from design.core.geometry import mesh as triangulate
from design.core.geometry import pose


# The larger lobes need a taller area. Turn them a quarter turn, then put
# the spacers beside the caps instead of in a row below the caps.
def zones(cam):
    """Part number -> (bed X, bed Y, rotation in degrees), in print order."""
    accent = cam.spec.accent
    if cam.spec.size == 3:
        lobes = {
            4: (172, 99, 90),
            6: (172, 35, 90),
            8: (225, 99, 90),
            10: (225, 35, 90),
        }
        hardware = {
            5: (165, 217, 90),
            9: (247.9, 217, 90),
            7: (189, 217, 0),
            11: (223.75, 217, 0),
            12: (206, 234, 0),
            13: (206, 247, 0),
        }
        trigger = (43, 238, 0)
        stem = (15.5, 76.5, 0)
    else:
        lobes = {4: (171, 79, 0), 6: (171, 31, 0), 8: (225, 79, 0), 10: (225, 31, 0)}
        hardware = {
            5: (182, 182, 0),
            9: (226, 182, 0),
            7: (183, 200, 0),
            11: (225, 200, 0),
            12: (204, 219, 0),
            13: (204, 237, 0),
        }
        trigger = (48, 237, 0)
        stem = (15.5, 75, 0)
    return (
        (f"{accent} lobes", accent, lobes),
        ("White hardware", "White", hardware),
        ("V2.2 trigger", "White", {3: trigger}),
        ("Black stem and bridge", "Black", {1: stem, 2: (50.5, 77, 0)}),
    )


BRIM = {"brim_type": "outer_only", "brim_width": "6"}
ZONE_SETTINGS = (
    {"enable_support": "0"},
    {"wall_generator": "classic"},
    {"enable_support": "0", **BRIM},
    {"bridge_angle": "60", **BRIM},
)
# The four plates in the alternate project use Bambu's two-column grid.
PLATE_ORDER = (0, 1, 3, 2)
UPGRADE_PARTS = {1, 2, 4, 6, 7, 8, 10, 11}
DESCRIPTIONS = {
    "single": "One A1 bed. Print the groups by object in order, stem last. ",
    "by_color": "Plates 1 to 3 each use one color. Skip plate 4 if you have a V2.2 trigger. ",
    "upgrade": "Reuse the V2.2 trigger, two spacers and both axles. Each plate uses one color. ",
}


def projects(cam, output_dir: Path):
    stem = Path(output_dir) / cam.title
    paths = {
        "single": stem.with_name(stem.name + " A1.3mf"),
        "by_color": stem.with_name(stem.name + " By color A1.3mf"),
    }
    if cam.spec.size == 2:
        paths["upgrade"] = stem.with_name(stem.name + " Upgrade A1.3mf")
    paths["stls"] = stem.with_name(stem.name + " STLs.zip")
    return paths


def profile(cam):
    """Three PETG Basic slots with shared A1 settings and the cam's colors."""
    cfg = a1_petg()
    add_third_slot(cfg)
    changes = {
        "wall_loops": "4",
        "wall_generator": "arachne",
        "brim_type": "no_brim",
        "enable_support": "1",
        "support_type": "normal(auto)",
        "support_style": "snug",
        "support_on_build_plate_only": "1",
        "support_interface_top_layers": "3",
        "support_interface_spacing": "0.25",
        "support_top_z_distance": "0.2",
        "elefant_foot_compensation": "0.15",
        "enable_arc_fitting": "0",
        "enable_prime_tower": "0",
        "print_sequence": "by object",
        "flush_into_support": "0",
        "support_threshold_angle": "40",
    }
    overrides = cfg["different_settings_to_system"]
    overrides[0] = ";".join(sorted(set(overrides[0].split(";")).union(changes)))
    colors = list(cam.colors.values())
    assert list(cam.colors) == ["Black", "White", cam.spec.accent]
    cfg.update(
        changes,
        curr_bed_type="Textured PEI Plate",
        filament_colour=colors,
        default_filament_colour=colors,
        extruder_colour=colors[:1],
        wipe_tower_x=["24"],
        wipe_tower_y=["181"],
        flush_volumes_matrix=["0", "576", "382", "121", "0", "272", "201", "570", "0"],
    )
    return cfg


def placed(cam, number, x, y, rotation):
    """Use one transform for the full solid and every matching filament volume."""
    part = cam.build()[number - 1]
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
        mat = pose(a=90) @ mat
    mat = pose(a=rotation) @ mat
    full = triangulate(part.solid).apply_transform(mat)
    offset = (
        np.array([x, y, 0]) - np.r_[full.bounds.mean(axis=0)[:2], full.bounds[0, 2]]
    )
    full.apply_translation(offset)
    mat[:3, 3] = offset
    pieces = [
        (label, color, triangulate(solid).apply_transform(mat))
        for label, color, solid in cam.materials(number)
    ]
    assert np.isclose(sum(m.volume for _, _, m in pieces), full.volume, atol=0.002)
    assert full.body_count == 1 and full.is_volume and abs(full.bounds[0, 2]) < 1e-5
    assert (full.bounds[0, :2] > 5).all() and (full.bounds[1, :2] < 253).all()
    return f"{number:02} {part.name}", full, pieces


def leaves(group):
    for name, _, volumes in group:
        for label, color, mesh in volumes:
            yield name[:2] + " " + label, color, mesh


def layout(cam):
    groups = []
    hulls = []
    for _, _, positions in zones(cam):
        group = [placed(cam, n, *xy) for n, xy in positions.items()]
        groups.append(group)
        parts = [MultiPoint(body.vertices[:, :2]).convex_hull for _, body, _ in group]
        assert all(a.distance(b) > 4 for a, b in combinations(parts, 2))
        hulls.append(
            MultiPoint(np.vstack([p.exterior.coords for p in parts])).convex_hull
        )
    gap = min(a.distance(b) for a, b in combinations(hulls, 2))
    assert gap > 73, gap
    assert all(body.bounds[1, 2] < 25 for group in groups[:-1] for _, body, _ in group)
    print(f"Minimum group gap before supports and brims: {gap:.2f} mm.")
    return groups


def origin(group, plate_index):
    """Return the group center on the 3MF grid and the translation for its parts."""
    bounds = np.stack([part.bounds for _, part, _ in group])
    center = np.r_[(bounds[:, 0, :2].min(0) + bounds[:, 1, :2].max(0)) / 2, 0.0]
    if plate_index is None:
        return center, center
    row, col = divmod(plate_index, 2)
    return np.array([128 + col * bp.PITCH, 128 - row * bp.PITCH, 0]), center


def project_groups(kind, groups):
    """Preserve the original part numbers on full-kit and upgrade plates."""
    if kind != "upgrade":
        return groups, PLATE_ORDER if kind == "by_color" else range(4)
    reduced = [
        [part for part in group if int(part[0][:2]) in UPGRADE_PARTS]
        for group in groups
    ]
    return reduced, tuple(i for i in PLATE_ORDER if reduced[i])


def package(cam, kind, path, groups):
    separate = kind != "single"
    plan = zones(cam)
    slots = {name: i for i, name in enumerate(cam.colors, 1)}
    groups, order = project_groups(kind, groups)
    meshes = [(name, mesh) for i in order for name, _, mesh in leaves(groups[i])]
    label = f"{cam.spec.accent} {cam.spec.size}"
    settings = profile(cam)
    files = bp.project_files(
        [(label, cam.colors["Black"], meshes)], path.stem, profile=settings
    )
    ET.register_namespace("", CORE[1:-1])
    root = ET.fromstring(files[MODEL])
    root.set("xmlns:BambuStudio", "http://schemas.bambulab.com/package/2021")
    cfg = ET.fromstring(files[MODEL_SETTINGS])
    count = len(order) if separate else 1
    for key in ("wipe_tower_x", "wipe_tower_y"):
        settings[key] *= count
    root.find(f"{CORE}metadata[@name='Application']").text = (
        "BambuStudio-" + settings["version"]
    )
    root.find(f"{CORE}metadata[@name='Description']").text = (
        DESCRIPTIONS[kind]
        + "Keep groups together. Tabletop toy only. Never use for climbing or loads."
    )
    res = root.find(CORE + "resources")
    bases = res.find(CORE + "basematerials")
    bases.clear()
    bases.set("id", "1")
    for name, color in cam.colors.items():
        ET.SubElement(bases, CORE + "base", name=name, displaycolor=color + "FF")
    build = root.find(CORE + "build")
    objects = {o.get("id"): o for o in res.findall(CORE + "object")}
    records = {n.get("id"): n for n in cfg.findall("object")}
    rows = list(build)
    for row in rows:
        res.remove(objects[row.get("objectid")])
    rows = iter(rows)
    build.clear()
    cfg.clear()
    titles = [zone[0] for zone in plan]
    if kind == "upgrade":
        titles[1] = "White caps"
    plates = []
    for i in range(count):
        name = titles[order[i]] if separate else f"{label} - four groups"
        plates.append(ET.Element("plate"))
        bp.metadata(plates[-1], plater_id=i + 1, plater_name=name, locked="false")
    for n, i in enumerate(order, 1):
        default = plan[i][1]
        label = f"{n} - {titles[i]}"
        key = str(100 + n)
        position, center = origin(groups[i], n - 1 if separate else None)
        parent = ET.SubElement(res, CORE + "object", id=key, name=label, type="model")
        refs = ET.SubElement(parent, CORE + "components")
        ET.SubElement(
            build, CORE + "item", objectid=key, transform=translation(position)
        )
        record = ET.SubElement(cfg, "object", id=key)
        bp.metadata(record, name=label, extruder=slots[default], **ZONE_SETTINGS[i])
        for name, color, _ in leaves(groups[i]):
            row = next(rows)
            old = row.get("objectid")
            ref = objects[old].find(".//" + CORE + "component")
            leaf = objects[ref.get("objectid")]
            leaf.set("pindex", str(slots[color] - 1))
            part = records[old].find("part")
            assert leaf.get("name") == name
            bp.set_value(part, "extruder", slots[color])
            if int(name[:2]) in (5, 9):
                bp.set_value(part, "enable_support", 0)
            if int(name[:2]) == 2:
                # The bridge now lies along bed Y. Keep the short roof span.
                bp.set_value(part, "bridge_angle", 0)
            at = np.fromstring(row.get("transform"), sep=" ")[-3:]
            ref.set("transform", translation(at - center))
            refs.append(ref)
            record.append(part)
        bp.metadata(
            ET.SubElement(plates[n - 1 if separate else 0], "model_instance"),
            object_id=key,
            instance_id=0,
            identify_id=n,
        )
    assert next(rows, None) is None
    cfg.extend(plates)
    files[MODEL] = ET.tostring(root, encoding="utf-8", xml_declaration=True)
    files[MODEL_SETTINGS] = ET.tostring(cfg, encoding="utf-8", xml_declaration=True)
    files[bp.SETTINGS] = json.dumps(
        settings, sort_keys=True, ensure_ascii=False
    ).encode()
    return files


def verify_project(cam, kind, path, groups):
    separate = kind != "single"
    plan = zones(cam)
    slots = {name: i for i, name in enumerate(cam.colors, 1)}
    groups, order = project_groups(kind, groups)
    with ZipFile(path) as z:
        root = ET.fromstring(z.read(MODEL))
        config = ET.fromstring(z.read(MODEL_SETTINGS))
        cfg = json.loads(z.read(bp.SETTINGS))
    assert cfg["filament_colour"] == list(cam.colors.values())
    assert cfg["print_sequence"] == "by object" and cfg["enable_prime_tower"] == "0"
    resources = {o.get("id"): o for o in root.findall(".//" + CORE + "object")}
    items = list(root.find(CORE + "build"))
    sheets = config.findall("plate")
    assert [len(p.findall("model_instance")) for p in sheets] == (
        [1] * len(order) if separate else [len(order)]
    )
    links = config.findall("plate/model_instance")
    recorded = []
    for n, (i, row, meta, link) in enumerate(
        zip(order, items, config.findall("object"), links, strict=True)
    ):
        key = row.get("objectid")
        assert key == meta.get("id") == bp.values(link)["object_id"]
        assert ZONE_SETTINGS[i].items() <= bp.values(meta).items()
        pos, center = origin(groups[i], n if separate else None)
        assert np.allclose(
            np.fromstring(row.get("transform"), sep=" ")[-3:], pos, rtol=0, atol=1e-6
        )
        refs = resources[key].find(CORE + "components")
        for ref, record, (name, color, mesh) in zip(
            refs, meta.findall("part"), leaves(groups[i]), strict=True
        ):
            entry = resources[ref.get("objectid")]
            assert entry.get("name") == name and record.get("id") == entry.get("id")
            assert (
                int(bp.values(record)["extruder"])
                == slots[color]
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
            recorded.append((int(name[:2]), color))
    expected = [(n, default) for _, default, positions in plan for n in positions] + [
        (3, "Black")
    ]
    if kind == "upgrade":
        expected = [p for p in expected if p[0] in UPGRADE_PARTS]
    assert sorted(recorded) == sorted(expected)
    n_parts = len({n for n, _ in recorded})
    print(
        f"{path.name}: verified {len(sheets)} plate(s), {n_parts} parts, {len(recorded)} registered volumes."
    )


def export(cam, output_dir: Path) -> tuple[Path, ...]:
    """Write, re-open and check each print project and every STL."""
    groups = layout(cam)
    paths = projects(cam, output_dir)
    for kind, path in paths.items():
        if kind != "stls":
            archive(path, package(cam, kind, path, groups))
            verify_project(cam, kind, path, groups)
    loose = {
        name + ".stl": mesh.export(file_type="stl")
        for group in groups
        for name, mesh, _ in group
    }
    archive(paths["stls"], dict(sorted(loose.items())))
    with ZipFile(paths["stls"]) as stls:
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
        "Verified 13 individually printable STLs. Use a project for the trigger inlay."
    )
    return tuple(paths.values())
