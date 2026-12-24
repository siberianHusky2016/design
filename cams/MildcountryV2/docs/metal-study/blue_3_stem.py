"""Flat-print replacement for the V2.1 Blue #3 stem. Dimensions in mm.

Run this script to build the two A1 projects and STLs. The existing round
bridge and keyed trigger are the mating parts. Never use for climbing.
"""

import json
from functools import lru_cache
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import trimesh
from shapely.geometry import Polygon

import blue_3_grip as grip
import prototype

# isort: split
from shared.cams.model import mesh_of, prism

from blue_3_bridge import HALF, STOP

HERE = Path(__file__).resolve().parent
PROFILE = HERE / "MildCountry V2.1 Blue 3 - One-swap stem trial A1.3mf"
BLACK = "#141414"
# Half widths measured from the split. Y distances start at the seating face.
ARM = 3.40
SPLIT = 1.60
DEPTH = 5.60
PAD = 4.40
BEVEL = 0.75
ROOT = 2.60
LATCH = 22.55
RAMP = 25.40
TIP = 30.20
PRESS = 0.90


@lru_cache(None)
def latch():
    """Two continuous arms with a round slot end, square catches and tapered noses."""
    side = [
        (ARM, -1),
        (ARM, LATCH),
        (PAD - 0.08, LATCH),
        (PAD, LATCH + 0.08),
        (PAD, RAMP),
        (3.15, TIP),
        (1.95, TIP),
        (1.85, LATCH),
        (SPLIT, ROOT),
    ]
    arc = [
        (SPLIT * np.cos(t), ROOT - SPLIT * np.sin(t))
        for t in np.linspace(0, np.pi, 41)[1:-1]
    ]
    outline = Polygon(side + arc + [(-x, y) for x, y in reversed(side)])
    body = prism(outline, DEPTH, -DEPTH / 2)

    # Relieve just the pad corners so the relaxed latch passes through the
    # rounded trigger bore. Preserve the full catch width at mid-depth.
    d = DEPTH / 2
    corner = [(PAD, d - BEVEL), (PAD - BEVEL, d)]
    upper = corner + [(-x, z) for x, z in reversed(corner)]
    seat = Polygon(upper + [(x, -z) for x, z in reversed(upper)])
    mask = prism(seat, TIP + 3).rotate((90, 0, 0)).translate((0, TIP + 1, 0))
    # Ease the depth transition into the existing shallow socket.
    nose = Polygon(
        [
            (-2, -d),
            (TIP - 0.6, -d),
            (TIP, -d + 0.6),
            (TIP, d - 0.6),
            (TIP - 0.6, d),
            (-2, d),
        ]
    )
    lead = prism(nose, 12, -6).transform([[0, 0, 1, 0], [1, 0, 0, 0], [0, 1, 0, 0]])
    return (body ^ mask ^ lead).translate((0, -STOP, HALF))


@lru_cache(None)
def _flex_mesh():
    # Subdivide the long shank edges for the bend in the clearance model.
    return latch().refine_to_length(1.0)


def pressed_latch(distance):
    """Approximate cantilever displacement at each shoulder, without a force model."""

    def bend(points):
        t = np.maximum(0, (points[:, 1] + STOP - ROOT) / (LATCH - ROOT))
        factor = np.where(t < 1, t**2 * (3 - t) / 2, 1 + 1.5 * (t - 1))
        points[:, 0] -= np.sign(points[:, 0]) * distance * factor
        return points

    return _flex_mesh().warp_batch(bend)


def stem(*, sample=False):
    return grip.grip(sample=sample) + latch()


def on_bed(solid):
    """Keep the keyway up and the long axes of both legs in the layer plane."""
    mesh = mesh_of(solid.rotate((0, 180, 0)))
    mesh.apply_translation(
        [128, 128, 0] - np.r_[mesh.bounds.mean(0)[:2], mesh.bounds[0, 2]]
    )
    return mesh


def settings():
    # Both slots in the original project use the same A1 PETG preset.
    # The flat part and its removable supports use only slot 1.
    with ZipFile(PROFILE) as z:
        cfg = json.loads(z.read(prototype.bp.SETTINGS))
    assert cfg["printer_model"] == "Bambu Lab A1" and cfg["nozzle_diameter"] == ["0.4"]
    assert cfg["filament_type"] == ["PETG", "PETG"]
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
    }
    keys = set(cfg["different_settings_to_system"][0].split(";"))
    cfg["different_settings_to_system"][0] = ";".join(sorted(keys.union(changes)))
    cfg.update(
        changes,
        curr_bed_type="Textured PEI Plate",
        extruder_colour=[BLACK],
        filament_colour=[BLACK, "#FFFFFF"],
        default_filament_colour=[BLACK, "#FFFFFF"],
    )
    return json.dumps(cfg, sort_keys=True, ensure_ascii=False)


def export():
    for sample, label in [(True, "Stem fit check"), (False, "Replacement stem")]:
        mesh = on_bed(stem(sample=sample))
        name = "V2.1 Blue 3 - " + label
        path = HERE / (name + ".stl")
        mesh.export(path)
        actual = trimesh.load_mesh(path)
        assert actual.is_volume and actual.body_count == 1
        assert np.allclose(actual.triangles, mesh.triangles, atol=2e-5, rtol=0)
        plates = [(label, BLACK, [(name, mesh)])]
        prototype.project(HERE / (name + " A1.3mf"), plates, settings())


if __name__ == "__main__":
    export()
