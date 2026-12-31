"""A1 PETG plates for the desk mechanism and the single-piece keychain."""

from io import BytesIO
from xml.etree import ElementTree as ET

import numpy as np
import trimesh as tm
from manifold3d import Manifold, OpType

from design.components.printing import bambu as bp
from design.components.printing.profiles import a1_petg, add_third_slot
from design.core.geometry import mesh_of
from design.products.keychains.alpine.pull.plate import _layout

from . import model as m


def profile(colors, count, *, multicolor=False):
    cfg = a1_petg()
    add_third_slot(cfg)
    cfg.update(
        curr_bed_type="Textured PEI Plate",
        filament_colour=colors,
        default_filament_colour=colors,
        extruder_colour=colors[:1],
        enable_support="0",
        enable_arc_fitting="0",
        print_sequence="by layer",
        enable_prime_tower="1" if multicolor else "0",
        wipe_tower_x=["24"] * count,
        wipe_tower_y=["180"] * count,
        flush_volumes_matrix=["0", "576", "382", "121", "0", "272", "201", "570", "0"],
        brim_type="no_brim",
        layer_height="0.2",
        initial_layer_print_height="0.2",
        wall_generator="arachne",
        wall_loops="4",
        sparse_infill_density="25%",
        elefant_foot_compensation="0.12",
        initial_layer_speed="15",
        initial_layer_infill_speed="20",
        initial_layer_acceleration="350",
        outer_wall_speed="30",
        inner_wall_speed="45",
        top_surface_speed="30",
        bridge_speed="25",
    )
    return cfg


def stl(t):
    centered = t.copy()
    centered.apply_translation(-np.r_[t.bounds.mean(axis=0)[:2], t.bounds[0, 2]])
    data = centered.export(file_type="stl")
    check = tm.load_mesh(BytesIO(data), file_type="stl")
    assert check.is_volume and check.is_watertight and check.body_count == 1
    np.testing.assert_allclose(check.bounds, centered.bounds, atol=0.00001)
    assert abs(check.volume - t.volume) < 0.01
    return data


def desk(directory):
    from . import spring

    colors = [m.DARK, m.ALLOY, m.BLUE]
    plates, files = [], {}
    for color, title in zip(colors, ["Graphite", "Silver", "Blue"]):
        bodies = []
        for p in [*m.kit(), m.guide_pin()]:
            if p.color != color:
                continue
            # The installed spring in the viewer has preload. Print it relaxed.
            print_body = spring.printable() if p.group == "spring" else p.body
            t = mesh_of(print_body.rotate((180, 0, 0)) if p.flip else print_body)
            files[p.name + ".stl"] = stl(t)
            bodies.append((p.name, t))
        _layout([t for _, t in bodies])
        plates.append((title, color, bodies))
    assert len(files) == 10
    project = bp.project_files(plates, "GRIGRI desk", profile=profile(colors, 3))
    bp.archive(directory / "Desk-A1.3mf", project)
    bp.archive(directory / "Desk-STL.zip", files)
    # Existing V3 owners need only the cam. V2 also needs the two clip eyes.
    (directory / "06 Cam.stl").write_bytes(files["06 Cam.stl"])
    upgrade = {n: data for n, data in files.items() if n[:2] in {"01", "06", "08"}}
    assert len(upgrade) == 3
    bp.archive(directory / "Desk-V2-upgrade.zip", upgrade)
    # The standard kit retains three single-filament plates. The standalone
    # replacement pairs the same cam with flush, bed-facing gray lettering and oval.
    cam, letters = m.kit()[5], m.cam_letters()
    bodies = [(p.name, mesh_of(p.body.rotate((180, 0, 0)))) for p in (cam, letters)]
    joint = cam.body + letters.body
    full = mesh_of(joint.rotate((180, 0, 0)))
    color_part(
        directory / "06 Cam-PRETZL-A1.3mf",
        full,
        bodies,
        [m.ALLOY, letters.color, m.BLUE],
        "PRETZL cam",
        "One cam with flush PRETZL lettering and an oval. Keep both volumes together. Display only.",
    )


def keychain(directory):
    parts = m.miniature()
    full = mesh_of(Manifold.batch_boolean([p.body for p in parts], OpType.Add))
    (directory / "Mini.stl").write_bytes(stl(full))
    mono = full.copy()
    _layout([mono])
    single = bp.project_files(
        [("One color", m.ORANGE, [("GRIGRI mini", mono)])],
        "GRIGRI mini",
        profile=profile([m.ORANGE, m.ALLOY, m.DARK], 1),
    )
    bp.archive(directory / "Mini-single-A1.3mf", single)
    bodies = [(p.name, mesh_of(p.body)) for p in parts]
    color_part(
        directory / "Mini-A1.3mf",
        full,
        bodies,
        [p.color for p in parts],
        "GRIGRI mini",
        "One fused keychain. Keep all three filament volumes together. No loads.",
        plate_name="Keychain",
        base_name="Mini",
        base_color=m.ORANGE,
    )


def color_part(
    destination,
    full,
    bodies,
    colors,
    title,
    description,
    *,
    plate_name=None,
    base_name=None,
    base_color=None,
):
    """Group bed-oriented filament volumes at a common origin."""
    assert abs(sum(t.volume for _, t in bodies) - full.volume) < 0.001
    files = bp.project_files(
        [(base_name or title, base_color or colors[0], bodies)],
        title,
        profile=profile(colors, 1, multicolor=True),
    )
    # Each material shares a single parent transform so Studio cannot drop the
    # upper volumes to the bed. The different Z origins come from project_files.
    ns = bp.CORE
    ET.register_namespace("", ns[1:-1])
    root = ET.fromstring(files[bp.MODEL])
    root.set("xmlns:BambuStudio", "http://schemas.bambulab.com/package/2021")
    root.find(ns + "metadata[@name='Description']").text = description
    settings = ET.fromstring(files[bp.MODEL_SETTINGS])
    res = root.find(ns + "resources")
    build = root.find(ns + "build")
    objects = {o.get("id"): o for o in res.findall(ns + "object")}
    materials = res.find(ns + "basematerials")
    materials.clear()
    materials.set("id", "1")
    rows = list(build)
    records = settings.findall("object")
    build.clear()
    settings.clear()
    parent = ET.SubElement(res, ns + "object", id="20", type="model", name=title)
    refs = ET.SubElement(parent, ns + "components")
    shift = [128, 128, 0] - np.r_[full.bounds.mean(axis=0)[:2], full.bounds[0, 2]]
    ET.SubElement(build, ns + "item", objectid="20", transform=bp.translation(shift))
    info = ET.SubElement(settings, "object", id="20")
    bp.metadata(info, name=title, extruder=1)
    for i, (row, rec, (name, _)) in enumerate(zip(rows, records, bodies, strict=True)):
        ET.SubElement(materials, ns + "base", name=name, displaycolor=colors[i] + "FF")
        old = objects[row.get("objectid")]
        ref = old.find(".//" + ns + "component")
        ref.set("transform", row.get("transform"))
        refs.append(ref)
        res.remove(old)
        objects[ref.get("objectid")].set("pindex", str(i))
        item = rec.find("part")
        bp.set_value(item, "extruder", i + 1)
        info.append(item)
    sheet = ET.SubElement(settings, "plate")
    bp.metadata(sheet, plater_id=1, plater_name=plate_name or title, locked="false")
    bp.metadata(
        ET.SubElement(sheet, "model_instance"),
        object_id=20,
        instance_id=0,
        identify_id=1,
    )
    for path, element in [(bp.MODEL, root), (bp.MODEL_SETTINGS, settings)]:
        files[path] = ET.tostring(element, encoding="utf-8", xml_declaration=True)
    bp.archive(destination, files)
