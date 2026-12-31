"""Compare the current Blue .3 with the catalogued Z4 photo and reference GLB.

The photograph is a visual registration. Only the meshes supply dimensions.
No physical print, reference asset or existing kit is changed by this module.
"""

import argparse
import json
from hashlib import sha256

import matplotlib as mpl
import numpy as np
import trimesh as tm
from matplotlib import pyplot as plt
from matplotlib.transforms import Affine2D
from PIL import Image

from references.cams.BlackDiamond.check import AXLE_PX, PX_PER_MM
from references.cams.BlackDiamond.compare import HERE, REFERENCE

from ... import render as rt
from ...fit import render as studio
from . import body, head, model, render

ROOT = model.OUT
ART = ROOT / "comparison"
INK = "#142b40"
SLATE = "#465f73"
BLUE = "#145ba5"
TEAL = "#006a65"
LINE = "#b6c9d3"
mpl.rcParams.update({"pdf.fonttype": 42, "font.family": "DejaVu Sans"})


def measure():
    """Register the two released poses at their exported axle origins."""
    catalog = json.loads((HERE.parent / "commercial.json").read_text())["z4"]
    assert sha256(REFERENCE.read_bytes()).hexdigest() == catalog["sha256"]
    reference = json.loads((HERE / "dimensions.json").read_text())
    data = {}
    for path, name in ((REFERENCE, "Z4"), (ROOT / "open.glb", "B4")):
        design = name == "B4"
        scene = tm.load_scene(path, process=False)
        parts = {}
        for label in scene.graph.nodes_geometry:
            if label.startswith("Sling"):
                continue
            transform, key = scene.graph[label]
            parts[label] = (
                scene.geometry[key].copy().apply_transform(transform).apply_scale(1000)
            )

        def bounds(prefix, parts=parts):
            rows = np.vstack(
                [shape.bounds for n, shape in parts.items() if n.startswith(prefix)]
            )
            return np.stack([rows.min(axis=0), rows.max(axis=0)])

        axle = bounds("14_axle_screw" if design else "Axle pins")
        assert np.allclose(axle.mean(axis=0)[:2], 0, atol=0.001)
        lobes = bounds(("06_", "07_") if design else "Lobe ")
        ends = bounds(("11_", "12_", "14_", "15_") if design else "Axle rivet heads")
        bar = bounds("05_" if design else "Trigger finger bar")
        loop = bounds("02_" if design else "Thumb loop jacket")
        guard = bounds("13_" if design else "RigidFlex slotted sleeve")
        rest = body.REST if design else -bounds("Thumb ridges")[0, 1]
        vals = {
            "open_span": np.ptp(lobes[:, 0]),
            "head_width": np.ptp(ends[:, 2]),
            "lobe_body": head.THICK if design else parts["Lobe front inner"].extents[2],
            "trigger_width": np.ptp(bar[:, 2]),
            "trigger_center": -bar[:, 1].mean(),
            "thumb_rest": rest,
            "trigger_to_thumb": rest + bar[:, 1].mean(),
            "loop_end": -loop[0, 1],
            "loop_width": np.ptp(loop[:, 2]),
            "cover_width": np.ptp(guard[:, 2]),
            "cover_length_including_ends": np.ptp(guard[:, 1]),
            "body_length": np.ptp(bounds("")[:, 1]),
        }
        data[name] = {k: round(float(v), 3) for k, v in vals.items()}
        data[name]["sha256"] = sha256(path.read_bytes()).hexdigest()
    assert np.isclose(
        data["Z4"]["open_span"],
        reference["manufacturer"]["widthRangeMm"][1],
        atol=0.005,
    )
    for key, field in (
        ("head_width", "headWidthMm"),
        ("lobe_body", "lobeWidthMm"),
        ("loop_end", "axleToLoopEndMm"),
    ):
        assert np.isclose(data["Z4"][key], reference["secondary"][field], atol=0.005)
    own = json.loads((ROOT / "head-checks.json").read_text())
    assert np.isclose(data["B4"]["open_span"], own["lobe_span_mm"][0], atol=0.005)
    assert np.isclose(data["B4"]["head_width"], own["axial_width_mm"], atol=0.005)
    data["scope"] = (
        "Released meshes in mm. Z4 is a photo-based reconstruction. Thumb contact compares the B4 shelf center and Z4 ridge tips. Sling excluded."
    )
    data["sources"] = [
        reference["manufacturer"]["instructions"],
        reference["secondary"]["source"],
        reference["visualSources"][0]["url"],
    ]
    (ART / "dimensions.json").write_text(json.dumps(data, indent=2) + "\n")
    return data


def shot(name, angle, field, height, axle, roll, pitch, pixels, spp):
    """Render an orthographic view with the axle at a fixed position in mm."""
    print_model = name == "B4"
    path = ROOT / "open.glb" if print_model else REFERENCE
    rot = rt.rotate(roll, 2) @ rt.rotate(pitch, 0) @ rt.rotate(angle, 1)
    groups, _ = studio.parts(path, print_model, rot)
    keep = []
    for label, meshes, mat in groups:
        for obj in meshes:
            obj.apply_translation(
                [axle - field / 2 if roll else 0, 0 if roll else height / 2 - axle, 100]
            )
            bb = obj.bounds
            if np.all(bb[0, :2] < [field / 2, height / 2]) and np.all(
                bb[1, :2] > [-field / 2, -height / 2]
            ):
                color = mat["baseColorFactor"][:3]
                if not print_model:
                    color = [
                        12.92 * v if v < 0.0031308 else 1.055 * v ** (1 / 2.4) - 0.055
                        for v in color
                    ]
                rgb = bytes(round(v * 255) for v in color).hex()
                # The jacket hides the strands in this opaque engineering view.
                if label == "Jacket":
                    rgb = "677783"
                keep.append(
                    rt.Part(label, 0, label, rgb, mat["metallicFactor"] > 0.5, obj)
                )
    return render.trace(keep, field, round(field * pixels), round(height * pixels), spp)


def photo_sheet(pixels, spp):
    # Same camera convention as the reference photo viewer. Present the
    # original catalog photograph rotated in the figure, with the sling visible.
    current = shot("B4", -70.245, 224, 66, 23, 90, -3.38, pixels, spp)
    fig = plt.figure(figsize=(12.8, 6.42), dpi=145)
    ax = fig.add_axes([0, 0, 1, 1], xlim=(-27, 285), ylim=(0, 156.5))
    ax.axis("off")

    def text(x, y, t, size=11, c=INK, weight="normal", align="left"):
        ax.text(
            x,
            y,
            t,
            fontsize=size,
            color=c,
            weight=weight,
            ha=align,
            va="center",
            zorder=4,
        )

    photo = Image.open(HERE.parent / "photos/Z4-0.3.jpg")
    w, h = photo.size
    # White space outside the camera strip is clipped by the chart viewport.
    half = w / (2 * PX_PER_MM)
    extent = (-half, half, -AXLE_PX / PX_PER_MM, (h - AXLE_PX) / PX_PER_MM)
    artist = ax.imshow(
        photo,
        extent=extent,
        transform=Affine2D().rotate_deg(-90).translate(0, 111) + ax.transData,
        aspect="auto",
        interpolation="lanczos",
    )
    artist.set_clip_path(
        mpl.patches.Rectangle((-27, 81), 312, 60, transform=ax.transData)
    )
    ax.imshow(
        current,
        extent=(-23, 201, 5, 71),
        aspect="auto",
        interpolation="lanczos",
        zorder=2,
    )
    text(-19, 148, "Black Diamond   /   Camalot Z4 .3", 15, INK, "bold")
    text(276, 148, "PRODUCT PHOTO", 9, SLATE, "bold", "right")
    text(-19, 75, "BlockDiamond   /   B4 Blue .3", 15, INK, "bold")
    text(276, 75, "STUDY 12   ·   CAD", 9, BLUE, "bold", "right")
    ax.plot([202, 202], [16, 58], color=LINE, lw=1)
    text(209, 51, "Same 186 mm reach", 11.5, TEAL, "bold")
    text(209, 42, "Axle center to loop end", 10, SLATE)
    text(209, 29, "The Z4 sling extends", 10, SLATE)
    text(209, 22, "about 86 mm farther.", 10, SLATE)
    text(
        -19,
        4,
        "Photo © Black Diamond Equipment     /     Photo scale and viewing angle are approximate.",
        8.6,
        SLATE,
    )
    fig.savefig(ROOT / "Z4-photo-vs-B4.png", dpi=145)
    plt.close(fig)


def sheet(pixels, spp, measurements):
    fig = plt.figure(figsize=(12, 6.38), dpi=150)
    ax = fig.add_axes([0, 0, 1, 1], xlim=(0, 148), ylim=(0, 78.69))
    ax.axis("off")
    for j, (label, title) in enumerate([("Z4", "Camalot Z4 .3"), ("B4", "B4 Blue .3")]):
        wide = f"{measurements[label]['head_width']:.2f}"
        thickness = f"{measurements[label]['lobe_body']:.2f}"
        x = 37 + 74 * j
        img = shot(label, -62, 70, 47, 21, 0, 13, pixels, spp)
        img.save(ART / (label + "-head.webp"), quality=95)
        ax.imshow(
            img,
            extent=(x - 35, x + 35, 17.5, 64.5),
            aspect="auto",
            interpolation="lanczos",
        )
        ax.text(x, 72.6, title, fontsize=18, color=INK, weight="bold", ha="center")
        ax.text(
            x,
            67.8,
            ["Z4 reconstruction", "Study 12 CAD"][j],
            fontsize=11,
            color=SLATE,
            ha="center",
        )
        ax.text(
            x,
            10.5,
            wide + " mm across axle ends",
            ha="center",
            fontsize=13,
            color=BLUE,
            weight="bold",
        )
        ax.text(
            x, 5.8, thickness + " mm lobe body", ha="center", fontsize=11, color=SLATE
        )
    ax.plot([74, 74], [4, 74], color=LINE, lw=0.8)
    fig.savefig(ROOT / "Z4-vs-B4-heads.png", dpi=145)
    plt.close(fig)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--pixels", type=int, default=12)
    ap.add_argument("--spp", type=int, default=49)
    args = ap.parse_args()
    ART.mkdir(parents=True, exist_ok=True)
    rt.dr.set_thread_count(10)
    data = measure()
    print(json.dumps(data, indent=2), flush=True)
    photo_sheet(args.pixels, args.spp)
    sheet(args.pixels, args.spp, data)
