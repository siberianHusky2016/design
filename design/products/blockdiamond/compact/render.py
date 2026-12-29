"""Matched renderings of the three compact heads and the MildCountry family.

Run python -m design.products.blockdiamond.compact.render after assembly export.
All comparisons use one orthographic scale and one axle datum within each row.
"""

import argparse
import hashlib
import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np
import trimesh as tm
from matplotlib import pyplot as plt

from design.core.geometry import mesh
from design.products.mildcountry.assemblies.cam import MildCountry
from design.products.mildcountry.specs import SIZES, VERSION

from .. import assembly
from .. import render as rt
from ..fit import render as studio

ROOT = Path(__file__).resolve().parents[4]
BUILD = ROOT / "build/blockdiamond/compact"
OUT = BUILD / "art"
FAMILY = ("red", "orange", "blue")
OLD = "previous"
LONG = "long"
MILD = ("mild1", "mild2", "mild3")
TITLES = dict(
    zip(
        FAMILY + MILD + (OLD, LONG),
        (
            "Red .1",
            "Orange .2",
            "Blue .3",
            "MildCountry #1",
            "MildCountry #2",
            "MildCountry #3",
            "Study 10   /   Blue .3",
            "2-inch screws",
        ),
        strict=True,
    )
)
INK = "#172f44"
SLATE = "#4b6071"
RULE = "#bfccd4"
PAPER = "#f9faf8"
ACCENTS = ("#b7303d", "#bb570d", "#1859a6")
COLORS = dict(
    zip(
        FAMILY + MILD + (OLD, LONG),
        ACCENTS + (INK, INK, INK, SLATE, SLATE),
        strict=True,
    )
)
mi = rt.mi


@dataclass(frozen=True)
class View:
    subjects: tuple
    yaw: float
    width: int
    height: int
    axle: int
    density: int


VIEWS = {
    "lineup": View(FAMILY, -60, 68, 218, 25, 9),
    "heads": View(FAMILY, 0, 50, 57, 21, 12),
    "families": View(FAMILY + ("mild1",), 0, 62, 50, 26, 8),
    "ranges": View(FAMILY + MILD, 0, 98, 68, 39, 6),
    "blue": View((OLD, "blue"), -49, 78, 66, 27, 10),
    "motion": View(FAMILY, 0, 50, 45, 21, 10),
    "axles": View(("blue", LONG), -90, 76, 72, 23, 11),
    "whole": View(("blue", "mild1"), -60, 90, 222, 30, 8),
}


def hash_file(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rubber(points, dia):
    """Close a circular tube around the exact planar O-ring centerline."""
    p = np.array(points, float)
    assert np.allclose(p[0], p[-1])
    p = p[:-1]
    tangent = np.roll(p, -1, axis=0) - np.roll(p, 1, axis=0)
    tangent /= np.linalg.norm(tangent, axis=1)[:, None]
    n = np.array((0, 0, 1.0))
    across = np.cross(tangent, n)
    t = np.linspace(0, 2 * np.pi, 14, endpoint=False)
    q = p[:, None, :] + (0.5 * dia) * (
        n * np.cos(t)[None, :, None] + across[:, None, :] * np.sin(t)[None, :, None]
    )
    a = np.arange(len(p) * len(t)).reshape(len(p), len(t))
    b = np.roll(a, -1, axis=1)
    c = np.roll(b, -1, axis=0)
    d = np.roll(a, -1, axis=0)
    f = np.vstack(
        [np.stack(part, axis=-1).reshape(-1, 3) for part in ((a, b, c), (a, c, d))]
    )
    result = tm.Trimesh(q.reshape((-1, 3)), f, process=False)
    if result.volume < 0:
        result.invert()
    assert result.is_volume
    return result


@lru_cache(None)
def mild(i):
    """Installed V2.7 assembly, including the printed wordmark, returns and hardware."""
    cam = MildCountry(SIZES[i])
    records = []

    def place(name, geom, hexcode, metal=False):
        records.append((name, geom, hexcode, metal))

    items = cam.installed() + cam.hardware()
    for obj, rest in zip(items, cam.transforms(0), strict=True):
        assert np.allclose(rest, obj.matrix)
        if obj.name == "Trigger":
            for name, material, solid in cam.materials(3):
                place(
                    name, mesh(solid).apply_transform(obj.matrix), cam.colors[material]
                )
        else:
            place(obj.name, obj.placed(), obj.color, obj.name.startswith("#6"))
    for name, color, dia, p in cam.lines(0):
        cut = name.endswith("wire")
        shape = assembly.tubing(np.asarray(p)) if cut else rubber(p, dia)
        place(name, shape, color, cut)
    for label, frames in cam.paths(0, frames=True):
        for j, f in enumerate(frames):
            place(
                f"{label} crimp {j}",
                mesh(assembly.crimp(f[:3, 3], f[:3, 2])),
                "#939fa9",
                True,
            )

    def length(items, axis):
        return np.ptp(
            np.concatenate(
                [m.vertices[:, axis] for name, m, _, _ in records if items(name)]
            )
        )

    span = length(lambda k: k.endswith(" lobe"), 0)
    body = length(lambda _: True, 1)
    wide = length(lambda k: k.endswith(" cap"), 2)
    assert abs(span - [52.0683, 65.2196, 84.7344][i - 1]) < 0.005
    assert np.isclose(wide, 75.2)
    assert all(np.isfinite(m.vertices).all() for _, m, _, _ in records)
    assert len(records) == 33, len(records)
    parts = []
    digest = hashlib.sha256()
    for name, shape, coat, metal in records:
        props = {
            "baseColorFactor": [
                *(np.asarray(bytes_to_rgb(coat), float) / 255).tolist(),
                1.0,
            ],
            "roughnessFactor": 0.40,
            "metallicFactor": 0.63 if metal else 0.065,
        }
        parts.append((name, [shape], props))
        digest.update(name.encode())
        digest.update(shape.vertices.astype("<f4").tobytes())
        digest.update(shape.faces.astype("<u4").tobytes())
    meta = {
        "family": "MildCountry",
        "version": VERSION,
        "size": i,
        "source": "design/products/mildcountry/assemblies/cam.py",
        "assembly": "MildCountry(SIZES[n]).installed(), hardware(), lines(0) and crimp frames",
        "sha256": hash_file(ROOT / "design/products/mildcountry/assemblies/cam.py"),
        "file": "design/products/mildcountry/assemblies/cam.py",
        "mesh_digest": digest.hexdigest(),
        "lobe_span_mm": round(float(span), 5),
        "head_width_mm": round(float(wide), 5),
        "body_length_mm": round(float(body), 5),
        "nodes": len(records),
        "axle_y": 0.0,
    }
    return parts, meta


def bytes_to_rgb(code):
    return list(bytes.fromhex(code.lstrip("#")))


def glb(key, closed=False):
    if key == LONG:
        assert not closed
        return BUILD / "blue" / "long.glb"
    name = "closed.glb" if closed else "open.glb"
    return (BUILD.parent / "fit" if key == OLD else BUILD / key) / name


def load(key, closed=False):
    if key in MILD:
        assert not closed
        groups, meta = mild(MILD.index(key) + 1)
        groups = [
            (n, [m.copy() for m in meshes], material) for n, meshes, material in groups
        ]
        return groups, dict(meta)
    path = glb(key, closed)
    digest = hash_file(path)
    groups, hidden = studio.parts(path, True, np.eye(4))
    assert not hidden
    assert hash_file(path) == digest

    def bounds(indices):
        pts = np.vstack(
            [x.bounds for n, meshes, _ in groups for x in meshes if n[:2] in indices]
        )
        return np.stack([pts.min(axis=0), pts.max(axis=0)])

    features = {n[:2] for n, _, _ in groups}
    assert {"06", "07", "11", "12", "14", "15"} <= features
    lobes = bounds({"06", "07"})
    caps = bounds({"11", "12", "14", "15"})
    center = bounds({"14"}).mean(axis=0)
    assert np.allclose(center[:2], 0, atol=0.001)
    assert sum(len(ms) for n, ms, _ in groups if n[:2] in ("06", "07")) == 4

    def y(*codes):
        return bounds(set(codes))[:, 1]

    meta = {
        "family": "BlockDiamond",
        "size": key,
        "file": str(path.relative_to(ROOT)),
        "sha256": digest,
        "nodes": sum(len(ms) for _, ms, _ in groups),
        "pose": "pulled" if closed else "released",
        "lobe_span_mm": round(float(np.ptp(lobes[:, 0])), 5),
        "head_width_mm": round(float(np.ptp(caps[:, 2])), 5),
        "body_length_mm": round(float(np.ptp(bounds(features)[:, 1])), 5),
        "axle_y": float(center[1]),
        "lobe_top_mm": round(float(lobes[1, 1]), 5),
        "trigger_width_mm": round(float(np.ptp(bounds({"05"})[:, 2])), 5),
        "trigger_station_mm": round(float(-y("05").mean()), 5),
        "loop_end_mm": round(float(-y("02")[0]), 5),
        "spiral_mm": round(float(np.ptp(y("13"))), 5),
        "lobe_srgb": next(
            [round(255 * v) for v in mat["baseColorFactor"][:3]]
            for n, _, mat in groups
            if n[:2] == "06"
        ),
    }
    return groups, meta


def panel(key, spec, closed, ppm, spp):
    groups, meta = load(key, closed)
    transform = rt.rotate(spec.yaw, 1)
    solids = [s for _, parts, _ in groups for s in parts]
    for s in solids:
        s.apply_transform(transform)
    pts = np.vstack([s.vertices for s in solids])
    lo, hi = pts.min(axis=0), pts.max(axis=0)
    visible = pts[(pts[:, 1] >= spec.axle - spec.height) & (pts[:, 1] <= spec.axle)]
    assert np.abs(visible[:, 0]).max() < spec.width / 2 - 0.4, (key, lo, hi)
    assert hi[1] < spec.axle - 0.5, (key, hi)
    if spec in (VIEWS["lineup"], VIEWS["whole"]):
        assert lo[1] > spec.axle - spec.height + 1
    for s in solids:
        s.apply_translation([0, spec.height / 2 - spec.axle, 0.09 - lo[2]])
    w, h = spec.width * ppm, spec.height * ppm
    scene = studio.scene(groups, True, w, h, spec.width, spp)
    for u, v in [(0, 0), (1, 1), (0.5, spec.axle / spec.height)]:
        ray, _ = scene.sensors()[0].sample_ray(0.0, 0.0, [u, v], [0.0, 0.0])
        assert np.allclose(
            np.asarray(ray.o).ravel()[:2],
            [(u - 0.5) * spec.width, (0.5 - v) * spec.height],
            atol=1.0e-4,
        )
        assert np.allclose(np.asarray(ray.d).ravel(), [0, 0, -1])
    rgb = np.array(mi.render(scene, seed=394), copy=True)[:, :, :3] * 1.135
    knee = 0.73
    rgb = np.minimum(rgb, knee) + (1 - knee) * (
        1 - np.exp(-np.maximum(rgb - knee, 0) / (1 - knee))
    )
    image = np.array(
        mi.Bitmap(np.ascontiguousarray(rgb)).convert(
            mi.Bitmap.PixelFormat.RGB, mi.Struct.Type.UInt8, True
        )
    )
    meta.update(
        {
            "yaw_deg": spec.yaw,
            "pitch_deg": 0,
            "roll_deg": 0,
            "axle_center_px": [w / 2, spec.axle * ppm],
            "pixels_per_mm": ppm,
            "panel_width_px": w,
            "panel_height_px": h,
            "camera_matrix": transform.tolist(),
        }
    )
    return image, meta


def render(view, ppm, spp):
    spec = VIEWS[view]
    cols = 3 if view == "ranges" else len(spec.subjects)
    subjects = spec.subjects * 2 if view == "motion" else spec.subjects
    nrows = len(subjects) // cols
    info = {
        "name": view,
        "orthographic": True,
        "pixels_per_mm": ppm,
        "yaw_deg": spec.yaw,
        "spp": spp,
        "rows": nrows,
        "columns": cols,
        "panel_width_mm": spec.width,
        "panel_height_mm": spec.height,
        "axle_y_mm": spec.axle,
        "sources": [],
    }
    panels = []
    for idx, k in enumerate(subjects):
        row, col = divmod(idx, cols)
        pulled = view == "motion" and row == 1
        rgb, data = panel(k, spec, pulled, ppm, spp)
        print(view, k, data["lobe_span_mm"], data["head_width_mm"], flush=True)
        data.update(
            {
                "model": k,
                "row": row,
                "column": col,
                "axle_clean_px": [
                    (col + 0.5) * spec.width * ppm,
                    (row * spec.height + spec.axle) * ppm,
                ],
            }
        )
        info["sources"].append(data)
        panels.append(rgb)
    raw = np.vstack(
        [np.hstack(panels[i : i + cols]) for i in range(0, len(subjects), cols)]
    )
    assert raw.shape[:2] == (nrows * spec.height * ppm, cols * spec.width * ppm)
    return raw, info


def write(out, view, rgb, info):
    """Annotate above the image so the working edges remain visible."""
    clean = out / f"{view}.jpg"
    mi.Bitmap(np.ascontiguousarray(rgb)).write(str(clean), quality=98)
    cols, rows = info["columns"], info["rows"]
    h, w = rgb.shape[0] // rows, rgb.shape[1]
    k = info["pixels_per_mm"]
    header, foot = round(w * 0.070), round(w * 0.047)
    H = rows * (h + header) + foot
    fig = plt.figure(figsize=(w / 155, H / 155), dpi=155, facecolor=PAPER)
    ax = fig.add_axes((0, 0, 1, 1), xlim=(0, w), ylim=(H, 0))
    ax.set_axis_off()

    def label(x, y, s, pt, col=INK, bold=False, align="center"):
        ax.text(
            x,
            y,
            s,
            ha=align,
            va="center",
            color=col,
            fontweight="bold" if bold else "normal",
            fontsize=pt * w / 1760,
        )

    for r in range(rows):
        y = r * (h + header)
        ax.imshow(
            rgb[r * h : (r + 1) * h],
            extent=(0, w, y + header + h, y + header),
            aspect="auto",
            interpolation="none",
        )
        for c in range(1, cols):
            x = c * w / cols
            ax.plot([x, x], [y + 0.2 * header, y + 0.8 * header], lw=0.9, color=RULE)
            ax.plot([x, x], [y + header, y + header + h], lw=1.7, color=PAPER)
    for item in info["sources"]:
        model = item["model"]
        x = (item["column"] + 0.5) * w / cols
        y = item["row"] * (h + header)
        name = TITLES[model]
        if view == "axles" and model == "blue":
            name = "1½-inch screws"
        if view == "blue" and model == "blue":
            name = "Study 11   /   Blue .3"
        if view == "whole":
            name = (
                "BlockDiamond   /   Blue .3"
                if model == "blue"
                else "MildCountry   /   Red #1"
            )
        if view in ("ranges", "families") and model in FAMILY:
            name = "B4   /   " + name
        if view == "motion":
            name += "   /   " + item["pose"].capitalize()
        label(
            x, y + 0.34 * header, name, 16.9 if cols < 4 else 15.1, COLORS[model], True
        )
        span = f"{item['lobe_span_mm']:.2f} mm"
        sub = span + " open span"
        if view in ("blue", "axles"):
            sub = span + f" open   /   {item['head_width_mm']:.2f} mm across caps"
        if view == "whole":
            sub = span + f" open   /   {item['body_length_mm']:.2f} mm long"
        if view == "motion":
            sub = span + " lobe span"
        label(x, y + 0.735 * header, sub, 11.7, SLATE)
        item["axle_labelled_px"] = [x, y + header + item["axle_center_px"][1]]
    y = H - foot / 2
    start = 0.034 * w
    length = 10 if view in ("heads", "motion", "blue") else 20
    end = start + length * k
    ax.plot([start, end], [y, y], lw=1.6, color=INK, solid_capstyle="butt")
    for x in [start, end]:
        ax.plot([x, x], [y - foot * 0.098, y + foot * 0.098], lw=1.3, color=INK)
    label(end + w * 0.012, y, f"{length} mm", 11.7, INK, True, "left")
    note = {
        "lineup": "BlockDiamond B4   /   Study 11   /   Released   /   Same scale",
        "heads": "BlockDiamond B4   /   Looking along the axles   /   Same scale",
        "families": "Three B4 sizes and the smallest MildCountry   /   Same scale",
        "ranges": "BlockDiamond and MildCountry   /   Released   /   All six at the same scale",
        "blue": "BlockDiamond B4   /   Same camera angle and scale",
        "motion": "BlockDiamond B4   /   Same scale   /   CAD endpoints",
        "axles": "Blue .3   /   Same scale   /   Only the screws and end caps change",
        "whole": "Largest B4 and smallest MildCountry   /   Same scale   /   Axles aligned",
    }[view]
    label(w * 0.967, y, note, 11.2, SLATE, False, "right")
    info.update(
        {
            "scale_bar_mm": length,
            "scale_bar_px": length * k,
            "labelled_height_px": H,
            "labelled_width_px": w,
            "clean_width_px": w,
            "clean_height_px": rgb.shape[0],
        }
    )
    fig.savefig(out / f"{view}.png", dpi=155)
    plt.close(fig)
    (out / f"{view}.json").write_text(json.dumps(info, indent=2) + "\n")


class Page:
    """A4 page in millimetres, with a downward y axis."""

    def __init__(self, title, number):
        self.fig = plt.figure(figsize=(210 / 25.4, 297 / 25.4), facecolor=PAPER)
        self.ax = self.fig.add_axes([0, 0, 1, 1], xlim=[0, 210], ylim=[297, 0])
        self.ax.set_axis_off()
        self.text(
            12, 12, "BLOCKDIAMOND    /    B4     •     STUDY 11", 9.0, ACCENTS[2], True
        )
        self.text(198, 12, number, 8.2, SLATE, True, "right")
        self.text(12, 23, title, 20.0, INK, True)
        self.rule(282)
        self.text(
            12,
            288.5,
            "Unprinted souvenir design. Never use for climbing or load support.",
            8,
            INK,
            True,
        )

    def text(self, x, y, msg, pt=8.5, c=INK, b=False, ha="left"):
        self.ax.text(
            x,
            y,
            msg,
            fontsize=pt,
            color=c,
            ha=ha,
            va="center",
            fontweight="bold" if b else "normal",
        )

    def rule(self, y):
        self.ax.plot([12, 198], [y, y], lw=0.55, color=RULE)

    def photo(self, image, x, y, w):
        h = image.shape[0] / image.shape[1] * w
        self.ax.imshow(
            image, extent=(x, x + w, y + h, y), aspect="auto", interpolation="none"
        )

    def save(self, out, name, title):
        self.fig.savefig(out / f"{name}.pdf", dpi=220, metadata={"Title": title})
        self.fig.savefig(out / f"{name}.png", dpi=172)
        plt.close(self.fig)


def read(out, name):
    return json.loads((out / f"{name}.json").read_text())


def overview(out):
    data = read(out, "motion")["sources"]
    mc = read(out, "families")["sources"][-1]
    gap = mc["lobe_span_mm"] - data[2]["lobe_span_mm"]
    assert gap > 0
    ranges = read(out, "ranges")["sources"]
    for axis in ("lobe_span_mm", "head_width_mm", "body_length_mm"):
        assert max(a[axis] for a in ranges[:3]) < min(a[axis] for a in ranges[3:])
    short, long = read(out, "axles")["sources"]
    assert short["head_width_mm"] < long["head_width_mm"] < mc["head_width_mm"]
    assert np.isclose(short["lobe_span_mm"], long["lobe_span_mm"])
    p = Page("Three smaller heads on one stem", "COMPACT SERIES")
    p.text(
        12,
        32,
        f"The largest B4 opens {gap:.2f} mm less than MildCountry #1, the smallest cam in that line.",
        9.4,
        SLATE,
    )
    p.photo(plt.imread(out / "lineup.jpg"), 30, 44, 150)
    for n, key in enumerate(FAMILY):
        x = 55 + n * 50
        p.text(x, 40, TITLES[key], 10, COLORS[key], True, "center")
        if n:
            p.ax.plot([x - 25] * 2, [44, 204.25], lw=1, color=PAPER)
    p.text(12, 212, "Lobe span at the two travel limits", 11, INK, True)
    p.text(198, 212, "CAD dimensions in mm", 8.3, SLATE, False, "right")
    p.rule(217.5)
    for x, s in zip(
        [12, 78, 116, 156, 198],
        ["Size", "Released", "Pulled", "Trigger travel", "Across caps"],
        strict=True,
    ):
        p.text(x, 223, s, 8.5, SLATE, True, "left" if x == 12 else "right")
    for n, key in enumerate(FAMILY):
        a, b = data[n], data[n + 3]
        y = 231 + 8 * n
        p.text(12, y, TITLES[key], 9, COLORS[key], True)
        travel = b["trigger_station_mm"] - a["trigger_station_mm"]
        assert travel > 0 and a["lobe_span_mm"] > b["lobe_span_mm"]
        for x, v in zip(
            [78, 116, 156, 198],
            [a["lobe_span_mm"], b["lobe_span_mm"], travel, a["head_width_mm"]],
            strict=True,
        ):
            p.text(x, y, f"{v:.2f}", 9.0, INK, False, "right")
    p.rule(253)
    red, _ = load("red", True)
    end_span = max(
        float(m.extents[0]) for n, ms, _ in red if n[:2] in ("11", "12") for m in ms
    )
    p.text(
        12,
        258,
        f"Red’s fixed end bars span {end_span:.2f} mm in the lobe view. They extend beyond the fully pulled lobes.",
        8.55,
        INK,
        True,
    )
    p.text(
        12,
        266,
        f"MildCountry #1 opens to {mc['lobe_span_mm']:.2f} mm and measures {mc['head_width_mm']:.2f} mm across the axle caps.",
        8.8,
        SLATE,
    )
    p.text(
        12,
        273,
        f"The largest B4 is {data[2]['body_length_mm']:.2f} mm long, including the loop. MildCountry #1 is {mc['body_length_mm']:.2f} mm long.",
        8.8,
        SLATE,
    )
    p.save(out, "study", "BlockDiamond B4 • Study 11 • Compact series")


def gauges(out):
    """Place images in physical units so a 100% A4 print keeps the CAD scale."""
    info = read(out, "ranges")
    thumb = plt.imread(out / "ranges.jpg")
    k = info["pixels_per_mm"]
    h, w = info["panel_height_mm"], info["panel_width_mm"]
    assert thumb.shape[:2] == (2 * h * k, 3 * w * k)
    p = Page("Open heads at actual size", "A4    /    100%")
    p.text(
        12,
        32,
        "Each pair shares an axle centerline. The labels give the widest span across the released lobes.",
        8.8,
        SLATE,
    )
    for item in info["sources"]:
        i, r = item["column"], item["row"]
        y = 46 + 75 * i
        # One millimetre of image is one PDF millimetre. Trim empty margins only.
        crop = 5 if r else 7
        window = thumb[
            r * h * k : ((r + 1) * h - 5) * k,
            (i * w + crop) * k : ((i + 1) * w - crop) * k,
        ]
        assert window.shape[:2] == ((h - 5) * k, (w - 2 * crop) * k)
        x = 110 if r else 12
        p.photo(window, x, y, w - 2 * crop)
        key = item["model"]
        p.text(
            x, y - 4.5, ("" if r else "B4   /   ") + TITLES[key], 9.7, COLORS[key], True
        )
        p.text(
            x + w - 2 * crop,
            y - 4.5,
            f"{item['lobe_span_mm']:.2f} mm",
            9.7,
            INK,
            True,
            "right",
        )
        yy = y + info["axle_y_mm"]
        for edge, sign in [(x, 1), (x + w - 2 * crop, -1)]:
            p.ax.plot([edge, edge + sign * 2.4], [yy] * 2, lw=0.64, color=SLATE)
    p.ax.plot([12, 62], [273] * 2, color=INK, lw=1.0, solid_capstyle="butt")
    for x in range(12, 63, 10):
        p.ax.plot([x, x], [272, 274], lw=0.75, color=INK)
    p.text(66, 273, "50 mm", 8.8, INK, True)
    p.text(
        198,
        273,
        "Print at 100% and check the line before comparing.",
        8.3,
        SLATE,
        False,
        "right",
    )
    p.save(out, "gauges", "BlockDiamond and MildCountry • Released heads • A4 at 100%")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("views", nargs="*", default=list(VIEWS))
    p.add_argument("--pilot", action="store_true")
    p.add_argument("--sheet-only", action="store_true")
    p.add_argument("--spp", type=int)
    p.add_argument("--threads", type=int, default=7)
    args = p.parse_args()
    out = OUT / "pilot" if args.pilot else OUT
    out.mkdir(exist_ok=True, parents=True)
    rt.dr.set_thread_count(args.threads)
    for view in [] if args.sheet_only else args.views:
        if view not in VIEWS:
            p.error(view)
        ppm = VIEWS[view].density
        write(
            out,
            view,
            *render(
                view,
                max(3, ppm // 2) if args.pilot else ppm,
                args.spp or (4 if args.pilot else 100),
            ),
        )
    if all((out / f"{v}.json").exists() for v in VIEWS):
        for v in VIEWS:
            for src in read(out, v)["sources"]:
                assert hash_file(ROOT / src["file"]) == src["sha256"], (
                    f"Render {v} again from the updated geometry."
                )
        overview(out)
        gauges(out)


if __name__ == "__main__":
    main()
