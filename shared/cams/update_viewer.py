"""Refresh geometry inside the self-contained Toytem and Needle viewer."""

import base64
import json
import re

import numpy as np

from shared.cams.model import (
    OPEN,
    ORANGE,
    PULL,
    SIZES,
    TOYTEM_FILAMENTS,
    build,
    mesh_of,
    reach,
    toytem_filament,
)
from shared.cams.paths import SHARED


def encode(array, dtype):
    return base64.b64encode(np.asarray(array, dtype=dtype).tobytes()).decode("ascii")


def cheek_faces(mesh, depth):
    """Select the recessed lettering and trim on the grip."""
    top = mesh.bounds[1, 2]
    engraving = (
        (mesh.triangles_center[:, 1] < -108.0)
        & (mesh.face_normals[:, 2] > 0.999)
        & np.isclose(mesh.triangles_center[:, 2], top - depth, atol=0.0001)
    )
    return encode(np.flatnonzero(engraving), "<u4")


def button_faces(mesh):
    """Separate the two white curves from the small accent-colored dot."""
    centers = mesh.triangles_center
    floor = (mesh.face_normals[:, 2] < -0.999) & np.isclose(centers[:, 2], 0.5, atol=1e-4)
    # The center dot and both arcs share their depth but use different fills.
    dot = np.hypot(centers[:, 0] - 0.035, centers[:, 1] - 0.42) < 0.5
    assert np.any(floor & dot) and np.any(floor & ~dot)
    return encode(np.flatnonzero(floor & ~dot), "<u4"), encode(np.flatnonzero(floor & dot), "<u4")


def geometry(part, split):
    mesh = mesh_of(part.solid)
    bits = 32 if len(mesh.vertices) > 65535 else 16
    letters = accent = ""
    if part.name.endswith("cheek"):
        letters = cheek_faces(mesh, 0.6)
        if not split:
            accent = cheek_faces(mesh, 0.4)
    elif split and part.name == "Front bar button":
        letters, accent = button_faces(mesh)
    return (
        encode(mesh.vertices, "<f4"),
        encode(mesh.faces, "<u4" if bits == 32 else "<u2"),
        bits,
        letters,
        accent,
    )


def poses(split, spec):
    pull = spec.pull if spec else PULL
    yield OPEN, OPEN
    yield pull, pull
    if split:
        if spec:
            yield OPEN + 0.16 * spec.travel, OPEN + 0.72 * spec.travel
        else:
            yield OPEN + 4, PULL - 6


def size_info(spec):
    spans = [
        [round(2 * reach("large", front, spec), 1), round(2 * reach("small", rear, spec), 1)]
        for front, rear in poses(True, spec)
    ]
    return {
        "number": spec.number if spec else 0,
        "color": spec.color if spec else ORANGE,
        "travel": spec.travel if spec else PULL - OPEN,
        "spans": spans,
    }


def dataset(split, store, spec=None):
    # Keep kit numbers stable across sizes. The two bands are separate supplies.
    index = {p.name: i + 1 for i, p in enumerate(build(split, spec=spec))}
    frames = []
    shape_ids = {}
    for front, back in poses(split, spec):
        records = []
        for part in build(split, front, back, returns="bands", spec=spec):
            # Only the bands change shape with travel. All other parts move rigidly.
            band = part.name.endswith("rubber band")
            assert band == (part.name not in index), part.name
            if band or part.name not in shape_ids:
                uid = store.setdefault(geometry(part, split), len(store))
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
    specs = [SIZES[i] for i in sorted(SIZES)]
    data.extend(dataset(True, meshes, spec) for spec in specs)
    sizes = [size_info(spec) for spec in [None, *specs]]
    # Show color previews in size order. Keep the original orange option.
    palette = {spec.color: spec.accent for spec in specs}
    palette.setdefault(ORANGE, "Orange")
    # The numbered projects group objects by plate, so kit numbers differ
    # from the project object IDs. Map by name before any color preview.
    plate_numbers = {name: i for i, name in enumerate(TOYTEM_FILAMENTS, 1)}
    plates = {p.name: plate_numbers[toytem_filament(p.name)] for p in build(True)}
    return (
        "window.partsData="
        + json.dumps(
            {
                "states": data,
                "shapes": list(meshes),
                "sizes": sizes,
                "plates": plates,
                "links": list(palette),
                "filamentNames": list(palette.values()),
            },
            separators=(",", ":"),
        )
        + ";"
    )


if __name__ == "__main__":
    path = SHARED / "docs/assembly.html"
    script = payload()
    text, count = re.subn(r"window\.partsData=\{[^\n]*?\};", lambda _: script, path.read_text())
    assert count == 1
    path.write_text(text)
