"""Bed layouts cut directly from the black oxide assembly, in millimetres."""

from itertools import combinations
from math import atan2, degrees

import numpy as np
import trimesh as tm

from cams.Toytem.src import oxide_project as project
from shared.cams import model as m

from . import OUTPUT, head, model

PROJECT = OUTPUT / "Toytem Red Oxide A1.3mf"
SUPPORTED = project.UPRIGHT | {"Front trigger", "Rear trigger"}

# Bed centres, seen from above with +Y away from the operator. One kit.
LAYOUT = (
    {
        "One-piece stem": (53, 125),
        "Thumb saddle": (117, 125),
        "Snap clip": (85, 68),
        "Front trigger": (191, 170),
        "Rear trigger": (191, 82),
    },
    {
        "Front left inner lobe": (83, 153),
        "Front right outer lobe": (83, 104),
        "Rear left inner lobe": (142, 153),
        "Rear right outer lobe": (142, 104),
        "Front axle sleeve": (187, 153),
        "Rear axle cap": (187, 104),
    },
    {
        "Front left link": (98, 128),
        "Front right link": (118, 128),
        "Rear left link": (138, 128),
        "Rear right link": (158, 128),
    },
)


def printed_parts():
    """Extract actual assembled solids. The raised paint lands print in graphite."""
    parts = {name: obj for name, _, obj in model.assembly()}
    trigger = parts["Front trigger"]
    for name, solid in parts.items():
        if name.startswith("Emblem "):
            trigger += solid
    parts["Front trigger"] = trigger
    # Text is recessed in the saddle for paint fill. Exclude separate paint,
    # steel, bands and the decorative sling from every print.
    return {name: parts[name] for group in LAYOUT for name in group}


def orient(name, part):
    # Only proper rotations of assembled pieces. The keyed lobes are handed.
    if name.endswith((" lobe", " link")):
        hand = -1 if "left" in name else 1
        side = -1 if name.startswith("Rear") else 1
        angle = m.angle_at(m.OPEN, head.spec)
        if name.endswith(" link"):
            x, y = m.crank(angle, head.spec)
            tilt = degrees(atan2(m.EYE_X - x, m.OPEN + y))
            part = part.rotate((0, 0, -hand * tilt))
        if hand == side:
            part = part.rotate((0, 180, 0))
    elif name in ("Rear trigger", "Rear axle cap", "Front axle sleeve"):
        part = part.rotate((0, 180, 0))
    elif name == "One-piece stem":
        # Build up from the two T feet, with both guide channels vertical.
        part = part.rotate((90, 0, 0))
    elif name == "Thumb saddle":
        part = part.rotate((-90, 0, 0))
    # The snap clip is already flat, with its spring arms in the XY plane.
    return part


def layout():
    parts = printed_parts()
    for name, coords in zip(project.PLATES, LAYOUT, strict=True):
        group = {}
        for key, (x, y) in coords.items():
            body = orient(key, parts[key])
            mesh = m.mesh_of(body)
            lo, hi = mesh.bounds
            shift = (x - (lo[0] + hi[0]) / 2, y - (lo[1] + hi[1]) / 2, -lo[2])
            mesh.apply_translation(shift)
            assert np.isclose(mesh.volume, parts[key].volume(), rtol=1e-5), key
            assert np.all(mesh.bounds[0, :2] >= 10) and np.all(
                mesh.bounds[1, :2] <= 246
            )
            group[key] = mesh
        for (a, sa), (b, sb) in combinations(group.items(), 2):
            gap = np.maximum(sa.bounds[0] - sb.bounds[1], sb.bounds[0] - sa.bounds[1])[
                :2
            ]
            assert gap.max() >= 7, (a, b, gap)
        yield name, group


def export(rebuild=True):
    OUTPUT.mkdir(parents=True, exist_ok=True)
    files, names = [], []
    for title, group in layout():
        path = OUTPUT / (title + ".stl")
        merged = tm.util.concatenate(list(group.values()))
        raw = merged.export(file_type="stl")
        if rebuild:
            path.write_bytes(raw)
        else:
            assert raw == path.read_bytes(), path
        reload = tm.load_mesh(path)
        assert reload.is_volume and reload.body_count == len(group), (
            title,
            reload.body_count,
            reload.is_volume,
        )
        assert np.isclose(reload.volume, merged.volume, rtol=1e-5)
        print(title, len(group), "closed parts,", round(reload.volume / 1000, 1), "cm³")
        files.append(path)
        names.append(list(group))
    return files, names


def spare_clip(rebuild=True):
    """A flat replacement so a worn clip does not require a whole new plate."""
    path = OUTPUT / "Snap-clip.stl"
    mesh = m.mesh_of(printed_parts()["Snap clip"])
    mesh.apply_translation(-mesh.bounds[0])
    raw = mesh.export(file_type="stl")
    if rebuild:
        path.write_bytes(raw)
    else:
        assert path.read_bytes() == raw
    solid = tm.load_mesh(path)
    assert (
        solid.is_volume and solid.body_count == 1 and np.isclose(solid.bounds[0, 2], 0)
    )
    return path
