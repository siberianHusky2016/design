"""Single-color A1 PETG bench trial. The supplied part orientations stay fixed."""

import io
import json
import re
from itertools import combinations
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import numpy as np
import trimesh as tm

from design.components.printing import bambu
from design.components.printing.profiles import a1_petg
from design.core.geometry import mesh_of

BED, EDGE, GAP = 256.0, 12.0, 10.0


def _layout(meshes):
    """Pack descending-height rows and center the smallest square envelope."""
    sizes = np.array([m.extents[:2] for m in meshes])
    limit = BED - 2 * EDGE
    order = np.argsort(-sizes[:, 1], kind="stable")
    best = None
    for width in range(int(np.ceil(sizes[:, 0].max())), int(limit) + 1):
        xy = np.zeros_like(sizes)
        x = y = row = 0.0
        for i in order:
            w, h = sizes[i]
            if x + w > width:
                x, y, row = 0.0, y + row + GAP, 0.0
            xy[i] = x, y
            x += w + GAP
            row = max(row, h)
        extent = (xy + sizes).max(axis=0)
        cost = max(extent), np.prod(extent)
        if max(extent) <= limit and (best is None or cost < best[0]):
            best = cost, xy + (BED - extent) / 2
    if best is None:
        raise ValueError("The oriented parts do not fit on the A1 plate.")
    for mesh, xy in zip(meshes, best[1]):
        mesh.apply_translation(np.r_[xy, 0.0] - mesh.bounds[0])
    for a, b in combinations(meshes, 2):
        separation = np.maximum(a.bounds[0] - b.bounds[1], b.bounds[0] - a.bounds[1])
        assert max(separation[:2]) >= GAP - 1e-5


def _check_mesh(mesh, reference):
    assert mesh.is_volume and mesh.is_watertight and mesh.is_winding_consistent
    assert mesh.body_count == 1 and len(mesh.faces) == len(reference.faces)
    np.testing.assert_allclose(mesh.bounds, reference.bounds, rtol=0, atol=1e-5)
    np.testing.assert_allclose(mesh.volume, reference.volume, rtol=1e-5)


def _check_project(dest, bodies, profile):
    with ZipFile(dest) as project:
        model = ET.fromstring(project.read(bambu.MODEL))
        assert json.loads(project.read(bambu.SETTINGS)) == profile
    assert model.get("unit") == "millimeter"
    objects = {obj.get("id"): obj for obj in model.findall("./{*}resources/{*}object")}
    items = model.findall("./{*}build/{*}item")
    assert len(items) == len(bodies)
    for item, (name, reference) in zip(items, bodies):
        component = objects[item.get("objectid")].find("./{*}components/{*}component")
        obj = objects[component.get("objectid")]
        assert obj.get("name") == name
        transform = np.fromstring(item.get("transform"), sep=" ").reshape(4, 3)
        assert np.array_equal(transform[:3], np.eye(3))
        vertices = [
            [float(v.get(k)) for k in "xyz"] for v in obj.iter(bambu.CORE + "vertex")
        ]
        faces = [
            [int(f.get(k)) for k in ("v1", "v2", "v3")]
            for f in obj.iter(bambu.CORE + "triangle")
        ]
        mesh = tm.Trimesh(np.array(vertices) + transform[3], faces, process=False)
        _check_mesh(mesh, reference)
        assert abs(mesh.bounds[0, 2]) < 1e-5 and mesh.bounds[1, 2] < BED
        assert min(mesh.bounds[0, :2]) >= EDGE - 1e-5
        assert max(mesh.bounds[1, :2]) <= BED - EDGE + 1e-5


def export(parts, dest, *, name_on_plate="Alpine pull"):
    """Write the plate and an adjacent ZIP of individual, bed-oriented STLs."""
    dest = Path(dest)
    if not parts or dest.suffix.lower() != ".3mf":
        raise ValueError("Supply at least one printable part and a .3mf path.")
    bodies = [(name, mesh_of(solid)) for name, solid in parts.items()]
    files = {}
    for name, mesh in bodies:
        mesh.apply_translation(-np.r_[mesh.bounds.mean(axis=0)[:2], mesh.bounds[0, 2]])
        filename = re.sub(r"[^A-Za-z0-9._ -]+", "-", name).strip(" .")
        data = mesh.export(file_type="stl")
        _check_mesh(tm.load_mesh(io.BytesIO(data), file_type="stl"), mesh)
        files[f"{filename}.stl"] = data
    _layout([mesh for _, mesh in bodies])
    cfg = a1_petg()
    cfg.update(
        curr_bed_type="Textured PEI Plate",
        print_sequence="by layer",
        enable_support="0",
        enable_prime_tower="0",
        enable_arc_fitting="0",
        brim_type="outer_only",
        brim_width="2",
        brim_object_gap="0.12",
        layer_height="0.2",
        initial_layer_print_height="0.2",
        wall_generator="arachne",
        wall_loops="4",
        sparse_infill_density="30%",
        elefant_foot_compensation="0.12",
        initial_layer_speed="15",
        initial_layer_infill_speed="20",
        initial_layer_acceleration="350",
        outer_wall_speed="30",
        inner_wall_speed="45",
        top_surface_speed="35",
    )
    plates = [(name_on_plate, "#ECE9E1", bodies)]
    bambu.archive(
        dest, bambu.project_files(plates, f"{name_on_plate} - bench trial", profile=cfg)
    )
    _check_project(dest, bodies, cfg)
    bambu.archive(dest.with_suffix(".zip"), files)
    return bodies
