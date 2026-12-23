"""Make a local A1 black PETG job for one Blue #3 set and one Cam D gate.

Run with a destination directory outside the source checkout. Uses the installed
Bambu Studio A1 profile on macOS. This only creates a file and never sends jobs.
"""

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np
import trimesh

import prototype as p

# isort: split
from cams.Toytem.src import oxide_project as studio

FILE = "Blue 3 Snap - Black and Cam D Gate - A1 PETG.3mf"
BLACK = "#000000"
POSITIONS = {
    1: (128, 193, -90),
    2: (128, 121, 0),
    3: (88, 57, 0),
    4: (65, 122, 0),
    8: (191, 122, 0),
}


def plate():
    kit = p.a.build(3)[:11]
    black = {
        i for i, part in enumerate(kit, 1) if part.color in (p.a.m.BLACK, p.a.GRAPHITE)
    }
    assert set(POSITIONS) == black
    objects = []
    for number, position in POSITIONS.items():
        part = kit[number - 1]
        objects.append((f"{number:02} {part.name}", p.on_bed(part, *position)))
    # The dedicated Cam D gate is already scaled. Only rotate it in the bed plane.
    gate = trimesh.load_mesh(p.a.ROOT / "carabiners/CamD/prints/Cam D gate.stl")
    assert np.allclose(gate.extents, [10.57581, 47.77325, 6.92898], atol=0.0001)
    gate.apply_transform(p.a.pose(a=-90))
    gate.apply_translation(
        [179, 57, 0] - np.r_[gate.bounds.mean(axis=0)[:2], gate.bounds[0, 2]]
    )
    objects.append(("Cam D gate", gate))
    assert len(objects) == 6
    for _, mesh in objects:
        assert mesh.body_count == 1 and mesh.is_volume and abs(mesh.bounds[0, 2]) < 1e-5
    p.check_spacing(objects)
    return [("Blue 3 Black + Cam D gate", BLACK, objects)]


def export(directory):
    directory.mkdir(exist_ok=True, parents=True)
    with (
        TemporaryDirectory() as tmp,
        patch.object(studio, "FILAMENT", "Bambu PETG Basic @BBL A1"),
    ):
        settings = studio._settings(Path(tmp), [BLACK])
    assert (
        settings["filament_colour"] == [BLACK]
        and settings["print_sequence"] == "by layer"
    )
    p.project(
        directory / FILE,
        plate(),
        json.dumps(settings, sort_keys=True, ensure_ascii=False),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    export(parser.parse_args().directory)
