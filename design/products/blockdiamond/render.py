"""Render the BlockDiamond assembly GLBs without changing the CAD.

Use Python 3.12 with Mitsuba 3.9, Trimesh 5.2, NumPy and Matplotlib.
After generating open.glb and closed.glb, run this command from the checkout root.

    python -m design.products.blockdiamond.render

Set --source and --output to change the default input or output directories.
For a quick composition check, add --width 600 --spp 16 --output build/blockdiamond/art/pilot.
The GLB uses metres. Placement, dimensions and view fields below use millimetres.
"""

import argparse
import json
import time
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt
import mitsuba as mi
import numpy as np
import trimesh as tm

mi.set_variant("llvm_ad_rgb")
import drjit as dr

BASE = Path(__file__).resolve().parents[3] / "build" / "blockdiamond"
T = mi.ScalarTransform4f
MODES = {
    "hero": (1050, 1.72),
    "detail": (1500, 0.69),
    "comparison": (1500, 0.80),
    "exploded": (1650, 0.74),
    "markings": (1220, 0.78),
}


@dataclass
class Part:
    name: str
    number: int
    label: str
    color: str
    steel: bool
    shape: tm.Trimesh


def read_parts(filename):
    """Apply scene transforms and preserve the original parts and display colors."""
    scene = tm.load_scene(filename)
    parts = []
    for node in scene.graph.nodes_geometry:
        matrix, key = scene.graph[node]
        mesh = scene.geometry[key].copy()
        mesh.apply_transform(matrix)
        mesh.apply_scale(1000)
        name = str(key)
        number, _, label = name.rsplit("_", 1)[0].partition("_")
        color = mesh.visual.material.baseColorFactor[:3].tobytes().hex()
        steel = mesh.visual.material.metallicFactor > 0.5 and label != "cable"
        parts.append(Part(name, int(number), label, color, steel, mesh))
    return sorted(parts, key=lambda p: p.number)


def rotate(angle, axis):
    return tm.transformations.rotation_matrix(np.deg2rad(angle), np.eye(3)[axis])


def linear(srgb):
    values = np.array([*bytes.fromhex(srgb)], dtype=float) / 255
    return np.where(
        values < 0.04045, values / 12.92, ((values + 0.055) / 1.055) ** 2.4
    ).tolist()


def material(color, steel):
    if steel:
        return {
            "type": "roughconductor",
            "material": "Cr",
            "distribution": "ggx",
            "alpha": 0.245,
        }
    return {
        "type": "roughplastic",
        "distribution": "ggx",
        "diffuse_reflectance": {"type": "rgb", "value": linear(color)},
        "int_ior": 1.465,
        "alpha": 0.32,
    }


def triangles(index, shapes, surface):
    geom = tm.util.concatenate(shapes)
    props = mi.Properties()
    props["bsdf"] = mi.load_dict(surface)
    m = mi.Mesh(
        f"form{index}",
        len(geom.vertices),
        len(geom.faces),
        props,
        has_vertex_normals=False,
    )
    attrs = mi.traverse(m)
    attrs["vertex_positions"] = np.asarray(geom.vertices, dtype=np.float32).ravel()
    attrs["faces"] = np.asarray(geom.faces, dtype=np.uint32).ravel()
    attrs.update()
    return m


def area_light(position, target, radii, power):
    world = T().look_at(origin=position, target=target, up=[0, 1, 0])
    return {
        "type": "rectangle",
        "to_world": world.scale([*radii, 1]),
        "emitter": {"type": "area", "radiance": {"type": "rgb", "value": power}},
    }


def exploded_delta(part):
    x, _, z = part.shape.bounds.mean(axis=0)
    side = np.sign(z)
    # Only rigid translations are applied. Each cable stays with its lobe.
    number = part.number
    if number == 1:
        return (0, 0, 0)
    if number == 2:
        return (0, -67, 0)
    if number == 3:
        return (0, -104, 69)
    if number == 4:
        return (0, -56, 0)
    if number == 5:
        return (0, -91, 72)
    if number == 13:
        return (0, -44, 0)
    if number in (6, 7, 16, 17):
        return (0, 0, side * (74 if x > 0 else 31))
    if number in (8, 9, 10, 11, 12):
        return (0, 0, side * {8: 19, 9: 65, 10: 112, 11: 132, 12: 132}[number] - z)
    if part.label.startswith("guide"):
        return (0, -78 if number == 14 else -98, -62)
    if number in (14, 15):
        return (0, 0, (173 if number == 14 else -152) - z)
    raise ValueError(part.name)


def position(source, mode, aspect):
    """Use one camera and one scale for both positions in the comparison."""
    display = []
    poses = ["open", "closed"] if mode == "comparison" else ["open"]
    matrices = {
        "hero": rotate(-14, 2) @ rotate(8, 0) @ rotate(-63, 1),
        "detail": rotate(73, 2) @ rotate(10, 0) @ rotate(-60, 1),
        "comparison": rotate(-64, 1),
        "exploded": rotate(-17, 0) @ rotate(-62, 1),
        "markings": rotate(3, 0) @ rotate(-87, 1),
    }
    matrix = matrices[mode]
    for pose in poses:
        camera_parts = read_parts(source / f"{pose}.glb")
        for part in camera_parts:
            if mode == "exploded":
                part.shape.apply_translation(exploded_delta(part))
            part.shape.apply_transform(matrix)
            if mode == "comparison":
                part.shape.apply_translation([-39 if pose == "open" else 39, 0, 0])
                part.name = f"{pose} {part.name}"
            display.append(part)
    bounds = np.array([p.shape.bounds for p in display])
    low, high = bounds[:, 0].min(0), bounds[:, 1].max(0)
    center = (low + high) / 2
    if mode == "comparison":
        center[:2] = [0, -41]
        field = 171
    elif mode == "markings":
        center[:2] = (matrix @ np.array([0, -97, 0, 1]))[:2]
        field = 94.0
    elif mode == "detail":
        center[:2] = (matrix @ np.array([0, -33.5, 0, 1]))[:2]
        field = 146
    else:
        field = max((high[0] - low[0]) * 1.13, (high[1] - low[1]) * 1.115 / aspect)
    paper_gap = 0.05
    anchors = {}
    for part in display:
        p = part.shape
        p.apply_translation([-center[0], -center[1], -low[2] + paper_gap])
        u, v = p.bounds.mean(axis=0)[:2]
        anchors[part.name] = [0.5 + u / field, 0.5 - v / (aspect * field)]
    return field, display, anchors


def studio(parts, field, width, height, spp, mode):
    sensor = {
        "type": "orthographic",
        "to_world": T()
        .look_at(origin=[0, 0, 1250], target=[0, 0, 0], up=[0, 1, 0])
        .scale([field / 2, field / 2, 1]),
        "near_clip": 0.1,
        "far_clip": 5000,
        "film": {
            "type": "hdrfilm",
            "pixel_format": "rgba",
            "width": width,
            "height": height,
            "rfilter": {"type": "gaussian", "stddev": 0.56},
        },
        "sampler": {"type": "multijitter", "sample_count": spp},
    }
    stage = {
        "type": "scene",
        "integrator": {
            "type": "path",
            "max_depth": 5,
            "rr_depth": 4,
            "hide_emitters": True,
        },
        "sensor": sensor,
        "sky": {
            "type": "constant",
            "radiance": {"type": "rgb", "value": [0.37, 0.395, 0.45]},
        },
        "left_box": area_light(
            [-220, 250, 426], [0, 0, 26], [198, 185], [4.3, 4.08, 3.88]
        ),
        "right_strip": area_light(
            [288, 3, 176], [0, 0, 20], [61, 196], [1.74, 2.08, 2.44]
        ),
        "bottom_rim": area_light(
            [-16, -270, 138], [0, 0, 23], [125, 27], [1.13, 1.28, 1.42]
        ),
    }
    if mode == "markings":
        stage["grazing_light"] = area_light(
            [-240, 156, 90], [0, 0, 36], [50, 135], [8.4, 8.4, 8.5]
        )
    if mode != "exploded":
        stage["paper"] = {
            "type": "rectangle",
            "to_world": T().scale(1100),
            "bsdf": {
                "type": "diffuse",
                "reflectance": {"type": "rgb", "value": linear("ebeae6")},
            },
        }
    groups = defaultdict(list)
    for part in parts:
        groups[part.color, part.steel].append(part.shape)
    for i, ((color, steel), shapes) in enumerate(groups.items()):
        stage[f"part_{i}"] = triangles(i, shapes, material(color, steel))
    return mi.load_dict(stage)


def lengths(source):
    """Visible dimensions from the actual poses, not the annotated estimates."""
    bounds = {}
    for pose in ("open", "closed"):
        bounds[pose] = {
            p.number: p.shape.bounds[:, 1] for p in read_parts(source / f"{pose}.glb")
        }
    opened, pulled = bounds["open"], bounds["closed"]
    assert np.allclose(opened[4], pulled[4])
    assert np.isclose(opened[13][0], pulled[13][0])
    return {
        "sleeves": [opened[13], pulled[13]],
        "grips": [opened[5].mean(), pulled[5].mean()],
        "seat": opened[4][1],
    }


def comparison_sheet(source, outdir, field):
    """Add dimensions to a registered projection of both poses."""
    mpl.rcParams.update(
        {"pdf.fonttype": 42, "font.family": "DejaVu Sans", "font.size": 10}
    )
    d = lengths(source)
    fig = plt.figure(figsize=(297 / 25.4, 210 / 25.4))
    ax = fig.add_axes([0, 0, 1, 1], xlim=(0, 297), ylim=(210, 0))
    ax.axis("off")
    navy, blue, bronze, muted = "#182332", "#124D97", "#874509", "#425262"

    def text(x, y, words, sz=10, weight="normal", color=navy, align="left", angle=0):
        ax.text(
            x,
            y,
            words,
            fontsize=sz,
            color=color,
            rotation=angle,
            ha=align,
            va="center",
            weight=weight,
        )

    def line(x, y, u, v, col=muted, wide=0.7, dash="-"):
        ax.plot(
            [x, u],
            [y, v],
            linestyle=dash,
            linewidth=wide,
            color=col,
            solid_capstyle="butt",
        )

    def dimension(x, y0, y1, col, caption, anchor):
        line(x, y0, x, y1, col, 0.82)
        for y in (y0, y1):
            line(x - 1.6, y, x + 1.6, y, col, 0.94)
            line(x, y, anchor, y, col, 0.47, ":")
        side = 1 if x > 148.5 else -1
        text(x + side * 3.9, (y0 + y1) / 2, caption, 9.7, "bold", col, angle=90)

    text(12, 9, "BLOCKDIAMOND    /    B4", 9, "bold", blue)
    text(285, 9, "CAD MOTION     /     mm", 9, "bold", muted, "right")
    line(12, 15, 285, 15, navy, 0.82)
    text(12, 25, "One pull, two travel distances", 18, "bold")
    text(
        285,
        25,
        "Unprinted souvenir   •   Never for climbing or load support",
        9.2,
        "normal",
        muted,
        "right",
    )
    fig_width = 171.0
    scale = fig_width / field
    top = 43.0
    body_h = fig_width * MODES["comparison"][1]
    middle = top + body_h / 2
    x0, x1 = 148.5 - fig_width / 2, 148.5 + fig_width / 2

    def yscreen(v):
        return middle - (v + 41) * scale

    ax.imshow(
        plt.imread(outdir / "comparison.jpg"),
        extent=(x0, x1, top + body_h, top),
        aspect="auto",
        zorder=-2,
    )
    for sign, heading, edges in zip((-1, 1), ("Released", "Pulled"), d["sleeves"]):
        x = 148.5 + sign * 39 * scale
        text(x, 37.5, heading, 12, "bold", navy, "center")
        dimension(
            x + sign * 26 * scale,
            yscreen(edges[1]),
            yscreen(edges[0]),
            blue,
            f"{np.ptp(edges):.2f} mm",
            x + sign * 9 * scale,
        )
    seat = yscreen(d["seat"])
    line(148.5 - 28 * scale, seat, 148.5 + 28 * scale, seat, muted, 0.72, "--")
    text(148.5, seat - 4, "Fixed seat", 9, "bold", muted, "center")
    travel = d["grips"][0] - d["grips"][1]
    shift = np.ptp(d["sleeves"][0]) - np.ptp(d["sleeves"][1])
    y1, y2 = map(yscreen, d["grips"])
    line(148.5, y1, 148.5, y2, bronze, 1.2)
    for y, sign in ((y1, -1), (y2, 1)):
        line(146.5, y, 150.5, y, bronze, 1.2)
        line(148.5, y, 148.5 + sign * 8 * scale, y, bronze, 0.9, ":")
    text(148.5, y1 - 8.2, f"{travel:.2f} mm", 9.3, "bold", bronze, "center")
    text(12, 68, "01   /   SLEEVE", 9.4, "bold", blue)
    text(12, 79, f"{shift:.2f} mm", 18, "bold", blue)
    text(12, 90, "The collar moves toward", 9.7)
    text(12, 96, "the fixed white seat.", 9.7)
    text(12, 105, "The spring compresses", 9.7)
    text(12, 111, "as the lobes turn inward.", 9.7)
    text(241, 112, "02   /   TRIGGER", 9.4, "bold", bronze)
    text(241, 123, f"{travel:.2f} mm", 18, "bold", bronze)
    text(241, 134, "The cables pull farther", 9.7)
    text(241, 140, "from the pivot than the", 9.7)
    text(241, 146, "collar pushes.", 9.7)
    text(241, 155, "Both views use the", 9.7)
    text(241, 161, "same scale.", 9.7)
    line(12, 188, 285, 188, navy, 0.82)
    text(
        12,
        198,
        "The dimensions come from the two CAD poses. Printed spring force, friction and return remain untested.",
        9.6,
        "normal",
        muted,
    )
    fig.savefig(
        outdir / "comparison.pdf",
        dpi=170,
        metadata={"Title": "BlockDiamond B4 • Spring and trigger travel"},
    )
    fig.savefig(outdir / "comparison-sheet.png", dpi=155)
    plt.close(fig)


def render(source, outdir, mode, width, spp):
    start = time.monotonic()
    default_width, aspect = MODES[mode]
    width = width or default_width
    height = round(width * aspect)
    field, parts, anchors = position(source, mode, aspect)
    scene = studio(parts, field, width, height, spp, mode)
    rgba = np.asarray(mi.render(scene, seed=224))
    rgb = rgba[:, :, :3] * 1.18
    # Roll off the highlights, then place the exploded view against plain paper.
    shoulder = 0.74
    rgb = np.minimum(rgb, shoulder) + (1 - shoulder) * (
        1 - np.exp(-np.maximum(rgb - shoulder, 0.0) / (1 - shoulder))
    )
    rgb += 1 - rgba[:, :, 3:4]
    target = outdir / f"{mode}.jpg"
    bitmap = mi.Bitmap(np.ascontiguousarray(rgb)).convert(
        mi.Bitmap.PixelFormat.RGB, mi.Struct.Type.UInt8, True
    )
    bitmap.write(str(target), quality=95)
    if mode in ("comparison", "exploded"):
        (outdir / f"{mode}.json").write_text(
            json.dumps({"field_mm": field, "centers": anchors}, indent=2) + "\n"
        )
    if mode == "comparison":
        comparison_sheet(source, outdir, field)
    print(
        f"{target} {width} × {height}, {spp} spp, {time.monotonic() - start:.1f} s",
        flush=True,
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("modes", nargs="*", default=list(MODES))
    p.add_argument("--source", type=Path, default=BASE)
    p.add_argument("--output", type=Path, default=BASE / "art")
    p.add_argument("--width", type=int)
    p.add_argument("--spp", type=int, default=121)
    p.add_argument("--threads", type=int, default=9)
    args = p.parse_args()
    dr.set_thread_count(args.threads)
    args.output.mkdir(parents=True, exist_ok=True)
    for mode in args.modes:
        render(args.source, args.output, mode, args.width, args.spp)


if __name__ == "__main__":
    main()
