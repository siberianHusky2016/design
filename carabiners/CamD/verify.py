"""Check the standard meshes and all three color projects.

Run from the repo root: python -m carabiners.CamD.verify
"""

from xml.etree import ElementTree as ET
from zipfile import ZipFile

import numpy as np
import trimesh

from design.components.hardware import carabiner


def read_part(root, number):
    obj = root.find(f".//{{*}}object[@id='{number}']")
    return trimesh.Trimesh(
        [[float(p.get(k)) for k in "xyz"] for p in obj.iterfind(".//{*}vertex")],
        [
            [int(t.get(k)) for k in ("v1", "v2", "v3")]
            for t in obj.iterfind(".//{*}triangle")
        ],
    )


def verify():
    frame, inlay, gate = carabiner.frame(), carabiner.inlay(), carabiner.gate()
    for part, bodies in ((frame, 1), (inlay, 23), (gate, 1)):
        assert part.is_volume and part.body_count == bodies

    # Geometry must be identical across color projects and shared components.
    for path in carabiner.PRINTS.glob("*.3mf"):
        with ZipFile(path) as archive:
            assert archive.testzip() is None
            root = ET.fromstring(archive.read("3D/3dmodel.model"))
        for number, expected in ((2, frame), (3, inlay), (5, gate)):
            actual = read_part(root, number)
            assert actual.is_volume
            np.testing.assert_allclose(actual.vertices, expected.vertices, atol=1e-10)
            np.testing.assert_array_equal(actual.faces, expected.faces)

    combined = trimesh.load_mesh(carabiner.PRINTS / "Cam D with Gate.stl")
    assert combined.is_volume and combined.body_count == 2
    # Binary STL rounds the translated gate vertices to float32.
    assert abs(combined.volume - frame.volume - gate.volume) < 1e-3
    print("Standard frame, inlay, gate and all three color projects agree.")


if __name__ == "__main__":
    verify()
