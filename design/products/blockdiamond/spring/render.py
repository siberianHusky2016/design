"""Optional three-pose spring illustration using Mitsuba 3.9.1."""

import argparse
from pathlib import Path

import drjit as dr
import mitsuba as mi
import numpy as np
import trimesh as tm

from . import CLOSED, FREE, INSTALLED, mesh

mi.set_variant("llvm_ad_rgb")
X = mi.ScalarTransform4f


def rotation(deg, n):
    return tm.transformations.rotation_matrix(np.deg2rad(deg), np.eye(3)[n])


def lamp(pos, size, linear):
    return {
        "type": "rectangle",
        "to_world": X()
        .look_at(origin=pos, target=[0, 0, 0], up=[0, 1, 0])
        .scale([*size, 1.0]),
        "emitter": {"type": "area", "radiance": {"type": "rgb", "value": linear}},
    }


def sleeve_asset(m):
    spec = mi.Properties()
    spec["bsdf"] = mi.load_dict(
        {
            "type": "roughplastic",
            "distribution": "ggx",
            "alpha": 0.26,
            "int_ior": 1.52,
            "diffuse_reflectance": {"type": "rgb", "value": [0.018, 0.023, 0.028]},
        }
    )
    obj = mi.Mesh("body", len(m.vertices), len(m.faces), spec, has_vertex_normals=False)
    v = mi.traverse(obj)
    v["vertex_positions"] = np.array(m.vertices, dtype=np.float32).ravel()
    v["faces"] = np.array(m.faces, dtype=np.uint32).ravel()
    v.update()
    return obj


def draw(out, samples=96, width=1750):
    # Three separate visualizations of the same part. Only one is printed.
    scene = {
        "type": "scene",
        "integrator": {"type": "path", "max_depth": 5, "rr_depth": 4},
        "sensor": {
            "type": "orthographic",
            "to_world": X()
            .look_at(origin=[0, 0, 200], target=[0, 0, 0], up=[0, 1, 0])
            .scale([49.4, 49.4, 1]),
            "near_clip": 165,
            "far_clip": 300,
            "film": {
                "type": "hdrfilm",
                "width": width,
                "height": round(width * 0.367),
                "rfilter": {"type": "gaussian", "stddev": 0.6},
            },
            "sampler": {"type": "multijitter", "sample_count": samples},
        },
        "ambient": {
            "type": "constant",
            "radiance": {"type": "rgb", "value": [0.48, 0.51, 0.56]},
        },
        "base": {
            "type": "rectangle",
            "to_world": X().scale(300),
            "bsdf": {
                "type": "diffuse",
                "reflectance": {"type": "rgb", "value": [0.86, 0.89, 0.87]},
            },
        },
        "key": lamp([-41, 64, 98], [65, 41], [3.57, 3.36, 3.26]),
        "fill": lamp([55, -6, 55], [11, 73], [2.54, 2.86, 3.4]),
        "rim": lamp([-12, -49, 48], [68, 6], [1.68, 1.80, 1.92]),
    }
    for i, h in enumerate((FREE, INSTALLED, CLOSED)):
        m = mesh(h)
        m.apply_translation([0, 0, -h / 2])
        m.apply_transform(
            rotation(-8, 2) @ rotation(23, 0) @ rotation(-90, 0) @ rotation(-123, 2)
        )
        m.apply_translation([(i - 1) * 32, 0, -m.bounds[0, 2] + 0.01])
        scene["form" + str(i)] = sleeve_asset(m)
    dr.set_thread_count(5)
    image = mi.render(mi.load_dict(scene), seed=7)
    img = dr.select(
        image < 0.72,
        image,
        0.72 + 0.28 * (1 - dr.exp(-dr.maximum(0, image - 0.72) / 0.28)),
    )
    mi.Bitmap(img).convert(mi.Bitmap.PixelFormat.RGB, mi.Struct.Type.UInt8, True).write(
        str(out), quality=95
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--output", type=Path, default=Path("build/blockdiamond/spring/poses.jpg")
    )
    p.add_argument("--width", type=int, default=1750)
    p.add_argument("--samples", type=int, default=96)
    args = p.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    draw(args.output, args.samples, args.width)
