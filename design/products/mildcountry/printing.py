"""A1 projects for one cam, a shared hardware batch and a size-specific kit.

The long stem prints last in the single-bed job. The five size-specific parts
and four dry-fit pieces each use monochrome plates.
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
from design.products.mildcountry.parts import head
from design.products.mildcountry.specs import VERSION


# The larger lobes need a taller area. Turn them a quarter turn, then put
# the spacers beside the caps instead of in a row below the caps.
def zones(cam, *, common=False):
    """Part number -> (bed X, bed Y, rotation in degrees), in print order."""
    accent = cam.spec.accent
    # Fixed hardware plate coordinates keep a shared batch independent of
    # the size used to request it. Only the complete Blue kit needs rotation.
    if cam.spec.size == 3 and not common:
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
        ("Curved trigger", "Black", {3: trigger}),
        ("White hardware", "White", hardware),
        (
            "Black stem, bridge and cover",
            "Black",
            {1: stem, 2: (50.5, 77, 0), 14: (50.5, 26, 0)},
        ),
    )


BRIM = {"brim_type": "outer_only", "brim_width": "6"}
ZONE_SETTINGS = (
    {"enable_support": "0"},
    {
        **BRIM,
        "enable_support": "1",
        # Support both curved wings without adding first-layer patches at
        # the wire saddles. The other groups retain the 40° project setting.
        "support_threshold_angle": "25",
        "wall_loops": "6",
        "sparse_infill_density": "40%",
        "sparse_infill_pattern": "gyroid",
        "outer_wall_speed": "45",
        "inner_wall_speed": "85",
        "top_surface_speed": "35",
        "bridge_speed": "25",
        "gap_infill_speed": "40",
        "overhang_2_4_speed": "40",
        "internal_solid_infill_speed": "85",
        "sparse_infill_speed": "85",
    },
    {
        "wall_generator": "classic",
        "layer_height": "0.12",
        "elefant_foot_compensation": "0.05",
    },
    {"bridge_angle": "60", **BRIM},
)
# Studio applies first-layer speed and acceleration to the whole project.
# Use the recovery profile only on jobs that contain the axles.
AXLE_MOTION = {
    "initial_layer_speed": "15",
    "initial_layer_infill_speed": "20",
    "initial_layer_acceleration": "350",
    "initial_layer_travel_acceleration": "1000",
    "default_acceleration": "1200",
    "outer_wall_acceleration": "600",
    "inner_wall_acceleration": "1000",
    "top_surface_acceleration": "600",
    "travel_acceleration": "1800",
    "travel_speed": "180",
}
# Brim and support bases are object settings. On the combined white plate
# the two spacers and both end plates share this outer brim.
AXLE_GROUP = {
    "brim_type": "outer_only",
    "brim_width": "3",
    "brim_object_gap": "0",
    "elefant_foot_compensation": "0.01",
    "raft_first_layer_expansion": "3.0",
    "support_object_xy_distance": "0.45",
    "support_interface_spacing": "0.10",
    "support_speed": "32",
    "support_interface_speed": "22",
}
# Keep the solid layup and slower walls local to the two shafts.
AXLE_SETTINGS = {
    "wall_loops": "8",
    "sparse_infill_density": "100%",
    "sparse_infill_pattern": "rectilinear",
    "outer_wall_speed": "28",
    "inner_wall_speed": "42",
    "gap_infill_speed": "28",
    "top_surface_speed": "25",
    "internal_solid_infill_speed": "38",
    "overhang_2_4_speed": "28",
    "sparse_infill_speed": "40",
    "bridge_speed": "25",
}
AXLES = frozenset((12, 13))
SHARED_PARTS = frozenset((2, 3, 5, 7, 9, 11, 12, 13, 14))
SIZED_PARTS = frozenset((1, 4, 6, 8, 10))
FIT_PARTS = AXLES | {2, 14}
FINISH_PARTS = SHARED_PARTS - FIT_PARTS
PLATE_ORDER = (0, 2, 3, 1)
COMMON_JOBS = frozenset(("shared", "fit", "finish", "trigger_only", "cover_only"))
PARTS = {
    "shared": SHARED_PARTS,
    "sized": SIZED_PARTS,
    "fit": FIT_PARTS,
    "finish": FINISH_PARTS,
    "trigger_only": frozenset((3,)),
    "cover_only": frozenset((14,)),
}
DESCRIPTIONS = {
    "single": "One A1 bed. Print the groups by object in order, stem last. ",
    "by_color": "Plates 1 to 3 each use one color. Plate 4 prints the trigger with its lettering. ",
    "shared": f"Nine parts for any V{VERSION} size. Add one sized kit to complete a cam. ",
    "sized": f"Four lobes and a matching stem. Add the nine shared V{VERSION} parts. ",
    "finish": f"Reuse the V{VERSION} fit pieces. Add these five parts to complete the shared set. ",
    "trigger_only": "One shared trigger. Print lettering up. Remove the supports under both wings. ",
    "cover_only": "One black screw cover for the bridge. Print the flat face down. ",
    "fit": "Check both snap axles and the screw cover in the bridge before printing the rest of the cam. ",
}


def projects(cam, output_dir: Path):
    base = Path(output_dir)
    return {
        "single": base / f"{cam.title} A1.3mf",
        "by_color": base / f"{cam.title} By color A1.3mf",
        "sized": base / f"{cam.title} Sized parts A1.3mf",
        "stls": base / f"{cam.title} STLs.zip",
    }


def common_projects(output_dir: Path):
    base = Path(output_dir)
    return {
        "shared": base / f"MildCountry V{VERSION} Shared A1.3mf",
        "fit": base / f"MildCountry V{VERSION} Axle fit A1.3mf",
        "finish": base / f"MildCountry V{VERSION} Complete fit set A1.3mf",
        "trigger_only": base / f"MildCountry V{VERSION} Trigger A1.3mf",
        "cover_only": base / f"MildCountry V{VERSION} Bridge cover A1.3mf",
        "shared_stls": base / f"MildCountry V{VERSION} Shared STLs.zip",
    }


def palette(cam, kind):
    """Only include filaments used by this print job."""
    if kind == "cover_only":
        return {"Black": cam.colors["Black"]}
    if kind in COMMON_JOBS:
        return {key: cam.colors[key] for key in ("Black", "White")}
    if kind == "sized":
        return {key: cam.colors[key] for key in ("Black", cam.spec.accent)}
    return cam.colors


def profile(cam, kind="single"):
    """Preserve slot-based flush volumes for each project palette."""
    cfg = a1_petg()
    inks = palette(cam, kind)
    if len(inks) == 3:
        add_third_slot(cfg)
    elif len(inks) == 1:
        for key, value in cfg.items():
            if (
                isinstance(value, list)
                and len(value) == 2
                and not key.startswith("machine_")
                and key != "start_end_points"
            ):
                value.pop()
        for key in ("inherits_group", "different_settings_to_system"):
            cfg[key].pop(-2)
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
    speeds = {"initial_layer_speed": "30", "initial_layer_infill_speed": "55"}
    if AXLES <= PARTS.get(kind, SHARED_PARTS):
        speeds = AXLE_MOTION
    for key, value in speeds.items():
        cfg[key] = [value]
    overrides[0] += ";" + ";".join(speeds)
    colors = list(inks.values())
    flush = np.array([[0, 576, 382], [121, 0, 272], [201, 570, 0]])
    indices = [list(cam.colors).index(key) for key in inks]
    cfg.update(
        changes,
        curr_bed_type="Textured PEI Plate",
        filament_colour=colors,
        default_filament_colour=colors,
        extruder_colour=colors[:1],
        wipe_tower_x=["24"],
        wipe_tower_y=["181"],
        flush_volumes_matrix=[str(flush[a, b]) for a in indices for b in indices],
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


def layout(cam, *, shared=False):
    groups = []
    hulls = []
    for _, _, positions in zones(cam, common=shared):
        group = [
            placed(cam, n, *xy)
            for n, xy in positions.items()
            if not shared or n in SHARED_PARTS
        ]
        groups.append(group)
        if not group:
            continue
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
    """Filter by print ID before centering each plate."""
    if kind not in PARTS:
        return groups, PLATE_ORDER if kind == "by_color" else range(4)
    reduced = [
        [part for part in group if int(part[0][:2]) in PARTS[kind]] for group in groups
    ]
    return reduced, tuple(i for i in PLATE_ORDER if reduced[i])


def part_settings(number):
    if number in AXLES:
        return AXLE_SETTINGS
    if number == 14:
        return {
            "enable_support": "0",
            "wall_loops": "4",
            "sparse_infill_density": "100%",
            "outer_wall_speed": "25",
            "inner_wall_speed": "40",
            "internal_solid_infill_speed": "35",
        }
    if number in (7, 11):
        # Fill the slim connecting section and slow down around the catch ledges.
        return {
            "wall_loops": "6",
            "sparse_infill_density": "100%",
            "sparse_infill_pattern": "rectilinear",
            "outer_wall_speed": "35",
            "inner_wall_speed": "65",
            "bridge_speed": "22",
            "internal_solid_infill_speed": "50",
            "overhang_2_4_speed": "30",
            "top_surface_speed": "32",
            "gap_infill_speed": "35",
        }
    if number in (5, 9):
        return {"enable_support": "0"}
    if number == 2:
        return {
            "bridge_angle": "0",
            "outer_wall_speed": "45",
            "inner_wall_speed": "85",
            "bridge_speed": "25",
            "gap_infill_speed": "40",
        }
    return {}


def group_settings(index, kind):
    if kind == "cover_only":
        return {"enable_support": "0", "brim_type": "outer_only", "brim_width": "3"}
    if index == 2 and kind != "finish":
        return ZONE_SETTINGS[index] | AXLE_GROUP
    return ZONE_SETTINGS[index]


def tip_supports(number, mesh):
    """Paint down-facing snap faces only, leaving the bearing surface clear."""
    stop = head.FACE + (head.SEAT if number == 12 else 0)
    x = mesh.triangles_center[:, 0] - mesh.bounds[:, 0].mean()
    return (abs(x) > stop + 0.01) & (mesh.face_normals[:, 2] < -0.55)


def package(cam, kind, path, groups):
    separate = kind != "single"
    plan = zones(cam, common=kind in COMMON_JOBS)
    inks = palette(cam, kind)
    slots = {name: i for i, name in enumerate(inks, 1)}
    groups, order = project_groups(kind, groups)
    meshes = [(name, mesh) for i in order for name, _, mesh in leaves(groups[i])]
    label = f"{cam.spec.accent} {cam.spec.size}"
    settings = profile(cam, kind)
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
    for name, color in inks.items():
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
    if kind in COMMON_JOBS:
        titles[3] = "Black bridge and cover"
    if kind == "cover_only":
        titles[3] = "Black bridge cover"
    if kind == "fit":
        titles[2] = "White axles A and B"
    if kind == "finish":
        titles[2] = "White caps and spacers"
    if kind == "sized":
        titles[3] = "Black stem"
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
        bp.metadata(
            record, name=label, extruder=slots[default], **group_settings(i, kind)
        )
        for name, color, mesh in leaves(groups[i]):
            row = next(rows)
            old = row.get("objectid")
            ref = objects[old].find(".//" + CORE + "component")
            leaf = objects[ref.get("objectid")]
            leaf.set("pindex", str(slots[color] - 1))
            part = records[old].find("part")
            assert leaf.get("name") == name
            if int(name[:2]) in AXLES:
                for face, paint in zip(
                    leaf.iter(CORE + "triangle"),
                    tip_supports(int(name[:2]), mesh),
                    strict=True,
                ):
                    if paint:
                        face.set("paint_supports", "4")
            bp.set_value(part, "extruder", slots[color])
            for setting, value in part_settings(int(name[:2])).items():
                bp.set_value(part, setting, value)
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
    plan = zones(cam, common=kind in COMMON_JOBS)
    inks = palette(cam, kind)
    slots = {name: i for i, name in enumerate(inks, 1)}
    groups, order = project_groups(kind, groups)
    with ZipFile(path) as z:
        root = ET.fromstring(z.read(MODEL))
        config = ET.fromstring(z.read(MODEL_SETTINGS))
        cfg = json.loads(z.read(bp.SETTINGS))
    assert cfg["filament_colour"] == list(inks.values())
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
        assert group_settings(i, kind).items() <= bp.values(meta).items()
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
            assert part_settings(int(name[:2])).items() <= bp.values(record).items()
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
            if int(name[:2]) in AXLES:
                painted = [
                    face.get("paint_supports") == "4"
                    for face in entry.iter(CORE + "triangle")
                ]
                assert np.array_equal(painted, tip_supports(int(name[:2]), mesh))
            recorded.append((int(name[:2]), color))
    expected = [(n, default) for _, default, positions in plan for n in positions] + [
        (3, "White")
    ]
    if kind in PARTS:
        expected = [p for p in expected if p[0] in PARTS[kind]]
    assert sorted(recorded) == sorted(expected)
    n_parts = len({n for n, _ in recorded})
    print(
        f"{path.name}: verified {len(sheets)} plate(s), {n_parts} parts, {len(recorded)} registered volumes."
    )


def _export(cam, paths, *, shared):
    groups = layout(cam, shared=shared)
    for kind, path in paths.items():
        if path.suffix == ".3mf":
            archive(path, package(cam, kind, path, groups))
            verify_project(cam, kind, path, groups)
    files = {
        name + ".stl": mesh
        for group in groups
        for name, mesh, _ in group
        if not shared or int(name[:2]) in SHARED_PARTS
    }
    archive_path = paths["shared_stls" if shared else "stls"]
    archive(
        archive_path,
        {name: mesh.export(file_type="stl") for name, mesh in sorted(files.items())},
    )
    with ZipFile(archive_path) as stls:
        assert len(stls.namelist()) == (9 if shared else 14)
        for name, whole in files.items():
            stl = trimesh.load_mesh(BytesIO(stls.read(name)), file_type="stl")
            assert (
                stl.is_volume and stl.body_count == 1 and abs(stl.bounds[0, 2]) < 1e-5
            ), name
            assert np.allclose(stl.triangles, whole.triangles, atol=3e-5, rtol=0), name
    print(
        f"Verified {len(files)} single-body STLs. Use a 3MF for the trigger lettering."
    )
    return tuple(paths.values())


def export(cam, output_dir: Path) -> tuple[Path, ...]:
    """One complete kit plus the five pieces specific to this size."""
    return _export(cam, projects(cam, output_dir), shared=False)


def export_common(cam, output_dir: Path) -> tuple[Path, ...]:
    """Shared kit, fit and finish plates and single-part print projects."""
    return _export(cam, common_projects(output_dir), shared=True)
