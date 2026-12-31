"""Three editable A1 plates for the V4.1 desk model. All dimensions are in mm."""

from pathlib import Path
from xml.etree import ElementTree as ET

import numpy as np

from design.components.printing import bambu as bp
from design.core.geometry import mesh_of
from design.products.blockdiamond.compact.plates import PLA
from design.products.keychains.alpine.pull.plate import _layout

from ..printing import profile, stl
from . import large_logo

PLATES = (
    ("White PETG + black inlay", "#FFFFFF", (3, 4, 5, 6, 7, 9, 12)),
    ("Black PETG - posts up", "#141414", (1, 2, 11)),
    ("Orange PLA - cover", "#FF9016", (8,)),
)


def _settings(reprint):
    colors = [color for _, color, _ in PLATES]
    cfg = profile(colors, 3, multicolor=True)
    # Use the resolved A1 Basic PLA settings for the cover alone. The separate
    # PETG beds retain their normal 70 C temperature and never print PLA.
    for key, (value,) in PLA.items():
        cfg[key][2] = value
    cfg.update(
        default_filament_profile=cfg["filament_settings_id"].copy(),
        flush_volumes_matrix=["0", "121", "800", "576", "0", "800", "800", "800", "0"],
        slow_down_layer_time=["14", "14", "12"],
        slow_down_min_speed=["10"] * 3,
    )
    changes = {
        "brim_width": "0",
        "bottom_shell_layers": "5",
        "sparse_infill_pattern": "gyroid",
        "bridge_speed": ["20"],
        "top_surface_speed": "25",
        "top_surface_line_width": "0.4",
        "top_surface_pattern": "monotonicline",
        "top_shell_layers": "6",
        "top_surface_acceleration": ["1000"],
        "flush_into_support": "0",
        "support_type": "normal(manual)",
        "support_style": "snug",
        "support_on_build_plate_only": "1",
        "support_top_z_distance": "0.2",
        # Clear the 5.6 mm stopper during removal, not just its 4.4 mm stem.
        "support_object_xy_distance": "1.25",
        "support_object_first_layer_gap": "0.55",
        "support_interface_top_layers": "3",
        "support_interface_spacing": "0.25",
        "support_base_pattern_spacing": "2.2",
        "support_remove_small_overhang": "0",
        "support_interface_speed": ["45"],
        "support_speed": ["90"],
    }
    cfg.update(changes)
    overrides = cfg["different_settings_to_system"]
    overrides[0] = ";".join(sorted(set(overrides[0].split(";")) | changes.keys()))
    overrides[1:4] = ["slow_down_layer_time"] * 2 + [
        "slow_down_layer_time;slow_down_min_speed"
    ]
    if reprint:
        # Reverse the shared profile's third material slot. On this A1 profile
        # the three-entry vectors hold filament or plate settings.
        for value in cfg.values():
            if isinstance(value, list) and len(value) == 3:
                value.pop()
        for key in ("inherits_group", "different_settings_to_system"):
            cfg[key].pop(-2)
        cfg["flush_volumes_matrix"] = ["0", "121", "576", "0"]
    return cfg


def _cam_settings(files, name, cam, inlay, shift, reprint):
    """Attach the upper inlay to the cam and paint only its lower ledges."""
    ns = bp.CORE
    ET.register_namespace("", ns[1:-1])
    root = ET.fromstring(files[bp.MODEL])
    root.set("xmlns:BambuStudio", "http://schemas.bambulab.com/package/2021")
    description = root.find(ns + "metadata[@name='Description']")
    description.text = (
        "GRIGRI V4.1 desk model only. Never use for climbing. Keep both cam "
        "volumes together. Only 06 uses supports."
    )
    res = root.find(ns + "resources")
    build = root.find(ns + "build")
    obj = {item.get("id"): item for item in res.findall(ns + "object")}
    config = ET.fromstring(files[bp.MODEL_SETTINGS])
    if reprint:
        # The common writer uses a three-bed grid. Drop the empty PLA bed
        # and its unused material, keeping the two occupied bed transforms.
        empty = config.findall("plate")[2]
        assert not empty.findall("model_instance")
        config.remove(empty)
        bases = res.find(ns + "basematerials")
        bases.remove(bases[-1])
        description.text += " Reuse the original Contour cover 08 and saddle 12."
    records = {bp.values(item)["name"]: item for item in config.findall("object")}
    for label, record in records.items():
        bp.metadata(record, enable_support=int(label == name))
    main = records[name]
    bp.metadata(main, support_filament=1, support_interface_filament=1)
    mesh = obj[main.find("part").get("id")]
    z = cam.triangles_center[:, 2]
    # Exclude the bed and the upper inlay. Paint both the flat underside
    # and the recessed seat above it, including the heel of the long post.
    mask = (cam.face_normals[:, 2] < -0.78) & (z > 0.3) & (z < 18.05 + shift[2])
    assert cam.area_faces[mask].sum() > 500
    for triangle, paint in zip(mesh.iter(ns + "triangle"), mask, strict=True):
        if paint:
            triangle.set("paint_supports", "4")

    # The shared 3MF writer centers each mesh independently. Make the inlay
    # a child of 06 with its original offset so it cannot drop to the bed.
    ink = records["06 PRETZL"]
    part = ink.find("part")
    bp.set_value(part, "extruder", 2)
    obj[part.get("id")].set("pindex", "1")
    main.append(part)
    refs = obj[main.get("id")].find(ns + "components")
    offset = inlay.bounds.mean(0) - cam.bounds.mean(0)
    ET.SubElement(
        refs,
        ns + "component",
        objectid=part.get("id"),
        transform=bp.translation(offset),
    )
    key = ink.get("id")
    res.remove(obj[key])
    build.remove(build.find(f"{ns}item[@objectid='{key}']"))
    config.remove(ink)
    plate = config.find("plate")
    plate.remove(
        next(
            i
            for i in plate.findall("model_instance")
            if bp.values(i)["object_id"] == key
        )
    )
    for path, node in ((bp.MODEL, root), (bp.MODEL_SETTINGS, config)):
        files[path] = ET.tostring(node, encoding="utf-8", xml_declaration=True)


def _project(directory, parts, meshes, *, reprint):
    bodies = {n: t.copy() for n, t in meshes.items()}
    cam = bodies[6]
    original = cam.bounds[0].copy()
    plates = []
    for title, color, ids in PLATES:
        if reprint:
            ids = [n for n in ids if n not in (8, 12)]
        if ids:
            _layout([bodies[n] for n in ids])
        plates.append((title, color, [(parts[n].name, bodies[n]) for n in ids]))
    shift = cam.bounds[0] - original
    letters = large_logo.letters()
    inlay = mesh_of(letters.body).apply_translation(shift)
    assert np.isclose(inlay.bounds[1, 2], cam.bounds[1, 2])
    assert (parts[6].body ^ letters.body).volume() < 1e-5
    plates[0][2].append(("06 PRETZL", inlay))
    title = "GRIGRI V4.1 reprint" if reprint else "GRIGRI V4.1"
    files = bp.project_files(plates, title, profile=_settings(reprint))
    _cam_settings(files, parts[6].name, cam, inlay, shift, reprint)
    name = "Desk-Reprint-A1.3mf" if reprint else "Desk-A1.3mf"
    bp.archive(directory / name, files)


def write(directory: Path):
    """Export both A1 projects and the eleven oriented, single-color STLs."""
    from .model import kit

    parts = {int(p.name[:2]): p for p in kit()}
    assert set(parts) == {n for _, _, ids in PLATES for n in ids}
    assert not any(parts[n].flip for n in (1, 2, 6, 8, 11))
    bodies = {
        n: mesh_of(p.body.rotate((180, 0, 0)) if p.flip else p.body)
        for n, p in parts.items()
    }
    stls = {parts[n].name + ".stl": stl(bodies[n]) for n in sorted(parts)}
    _project(directory, parts, bodies, reprint=False)
    _project(directory, parts, bodies, reprint=True)
    bp.archive(directory / "Desk-STL.zip", stls)
