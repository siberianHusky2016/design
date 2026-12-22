"""Refresh geometry inside the self-contained Toytem and Needle viewer."""

import base64
import json
import re

import numpy as np
from model import OPEN, PULL, ROOT, build, mesh_of


def encode(array, dtype):
    return base64.b64encode(np.asarray(array, dtype=dtype).tobytes()).decode("ascii")


def cheek_faces(mesh, depth):
    """Return face indices for the horizontal floors of actual loop recesses."""
    top = mesh.bounds[1, 2]
    engraving = (
        (mesh.triangles_center[:, 1] < -108.0)
        & (mesh.face_normals[:, 2] > 0.999)
        & np.isclose(mesh.triangles_center[:, 2], top - depth, atol=0.0001)
    )
    return encode(np.flatnonzero(engraving), "<u4")


def geometry(part):
    mesh = mesh_of(part.solid)
    bits = 32 if len(mesh.vertices) > 65535 else 16
    cheek = part.name.endswith("cheek")
    return (
        encode(mesh.vertices, "<f4"),
        encode(mesh.faces, "<u4" if bits == 32 else "<u2"),
        bits,
        cheek_faces(mesh, 0.6) if cheek else "",
        cheek_faces(mesh, 0.4) if cheek else "",
    )


def dataset(split, store):
    # Keep the object IDs of the print plate. Each band is a separate supply.
    index = {p.name: i + 1 for i, p in enumerate(build(split))}
    poses = [(OPEN, OPEN), (PULL, PULL)]
    if split:
        poses.append((OPEN + 4, PULL - 6))
    frames = []
    shape_ids = {}
    for front, back in poses:
        records = []
        for part in build(split, front, back, returns="bands"):
            # Only the bands change shape with travel. All other parts move rigidly.
            band = part.name.endswith("rubber band")
            assert band == (part.name not in index), part.name
            if band or part.name not in shape_ids:
                uid = store.setdefault(geometry(part), len(store))
                if not band:
                    shape_ids[part.name] = uid
            else:
                uid = shape_ids[part.name]
            records.append(
                [
                    part.name,
                    index.get(part.name, 0),
                    uid,
                    part.matrix.flatten().round(8).tolist(),
                    part.color,
                ]
            )
        assert len(records) == len(index) + 2
        frames.append(records)
    return frames


def payload():
    meshes = {}
    data = [dataset(flag, meshes) for flag in (True, False)]
    return (
        "window.partsData="
        + json.dumps({"states": data, "shapes": list(meshes)}, separators=(",", ":"))
        + ";"
    )


if __name__ == "__main__":
    path = ROOT / "docs/cams/pocket/assembly.html"
    script = payload()
    text, count = re.subn(r"window\.partsData=\{[^\n]*?\};", lambda _: script, path.read_text())
    assert count == 1
    path.write_text(text)
