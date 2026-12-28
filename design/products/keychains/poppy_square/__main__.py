"""Rebuild the square Poppy model and the offline comparison viewer."""

import argparse
import json
from base64 import b64encode
from pathlib import Path

import numpy as np
import trimesh as tm

from . import leaf, rocker
from .compact import compact

HERE = Path(__file__).resolve().parent
REFERENCE = HERE / "reference"


def motion():
    edge = np.array(rocker.fan().exterior.coords)
    poses = []
    for angle in range(leaf.MAX + 1):
        span = np.max((edge @ rocker.rot(-angle).T)[:, 0])
        poses.append(
            {
                "span": round(float(span), 5),
                "xy": leaf.profile(angle).round(5).ravel().tolist(),
            }
        )
    return {"max": leaf.MAX, "rootAngle": leaf.ANGLE, "poses": poses}


def viewer(glb):
    original = REFERENCE / "Poppy-squeeze.glb"
    before = tm.load_scene(original, process=False)
    now = tm.load_scene(glb, process=False)
    # The viewer reuses the six identical fastener and sleeve meshes.
    shared = [
        name
        for name, mesh in before.geometry.items()
        if name in now.geometry
        and np.array_equal(mesh.faces, now.geometry[name].faces)
        and np.array_equal(mesh.vertices, now.geometry[name].vertices)
        and np.array_equal(mesh.vertex_normals, now.geometry[name].vertex_normals)
    ]
    data = {
        "__CAD_BINARY__": b64encode(compact(glb.read_bytes())).decode("ascii"),
        "__PREV_MESH__": b64encode(compact(original.read_bytes(), skip=shared)).decode(
            "ascii"
        ),
        "__MOTION__": json.dumps(motion(), separators=(",", ":")),
        "__PREV_MOTION__": (REFERENCE / "stroke.json").read_text().strip(),
    }
    template = (HERE / "viewer.html.in").read_text()
    for marker, value in data.items():
        assert template.count(marker) == 1, marker
        template = template.replace(marker, value)
    return template


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path, default=Path("build/keychains/poppy_square")
    )
    output = parser.parse_args().output
    output.mkdir(parents=True, exist_ok=True)
    glb = output / "Poppy-square.glb"
    rocker.export(rocker.solids(), glb)
    html = glb.with_suffix(".html")
    html.write_text(viewer(glb))
    print(html)


if __name__ == "__main__":
    main()
