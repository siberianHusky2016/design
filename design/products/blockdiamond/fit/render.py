"""Compare the actual released GLBs at one orthographic scale in each view.

Run python -m design.products.blockdiamond.fit.render from the repository
root with Mitsuba 3. The Z4 is the independent local reconstruction.
"""

import argparse
import hashlib
import json
import struct
from pathlib import Path

import matplotlib as mpl
import numpy as np
import trimesh as tm
from matplotlib import pyplot as plt

from .. import render as rt

mi = rt.mi
T = rt.T
ROOT = Path(__file__).resolve().parents[4]
BUILD = ROOT / "build/blockdiamond"
FILES = (
    ROOT / "references/cams/BlackDiamond/Z4-0.3.glb",
    BUILD / "square/open.glb",
    BUILD / "fit/open.glb",
)
TARGET = BUILD / "fit/art"
VIEWS = {
    # yaw, camera width and height per model, axle row in mm, pixels/mm
    "compare": (-60, 82, 225, 29, 8),
    "front": (-90, 80, 172, -22, 8),
    "side": (0, 36, 83, -21, 14),
}
INK = "#132e45"
SLATE = "#486173"
BLUE = "#1656a6"
ACCENT = "#036b61"
PAPER = "#fbfbf8"
NAMES = ("Z4  /  Reference", "B4  /  Study 09", "B4  /  Study 10")
mpl.rcParams.update({"pdf.fonttype": 42, "font.family": "DejaVu Sans"})


def gfile(f):
    raw = f.read_bytes()
    return json.loads(raw[20 : 20 + struct.unpack_from("<I", raw, 12)[0]])


def parts(f, as_souvenir, rotation):
    g = gfile(f)
    mats = {q["name"]: q["pbrMetallicRoughness"] for q in g["materials"]}
    scene = tm.load_scene(f, process=False)
    parts = {}
    omit = []
    for node in scene.graph.nodes_geometry:
        mat, key = scene.graph[node]
        if node.startswith("Sling"):
            omit.append(node)
            continue
        m = scene.geometry[key].copy()
        m.apply_transform(mat).apply_scale(1000).apply_transform(rotation)
        name = m.visual.material.name
        parts.setdefault(name, []).append(m)
    if not as_souvenir:
        assert len(omit) == 4
    return [(name, mesh, mats[name]) for name, mesh in parts.items()], omit


def finish(name, material, print_model):
    p = material["baseColorFactor"]
    color = np.asarray(p[:3])
    if print_model:
        color = np.where(
            color < 0.04045, color / 12.92, ((color + 0.055) / 1.055) ** 2.4
        )
    props = {
        "type": "principled",
        "base_color": {"type": "rgb", "value": color.tolist()},
        "metallic": material["metallicFactor"],
        "roughness": material["roughnessFactor"],
        "specular": 0.38,
    }
    if name == "Jacket":
        props = {"type": "mask", "opacity": p[3], "mat": props}
    return props


def triangles(index, parts, bsdf, smooth):
    props = mi.Properties()
    props["bsdf"] = mi.load_dict(bsdf)
    verts = np.array([len(o.vertices) for o in parts])
    vs = np.concatenate([o.vertices for o in parts])
    fs = np.concatenate(
        [o.faces + k for o, k in zip(parts, np.r_[0, verts.cumsum()[:-1]])]
    )
    m = mi.Mesh(f"shape{index}", len(vs), len(fs), props, has_vertex_normals=smooth)
    q = mi.traverse(m)
    q["vertex_positions"] = np.asarray(vs, dtype="f4").ravel()
    q["faces"] = np.asarray(fs, dtype="u4").ravel()
    if smooth:
        q["vertex_normals"] = (
            np.concatenate([o.vertex_normals for o in parts]).astype("f4").ravel()
        )
    q.update()
    return m


def scene(parts, b4, w, h, F, spp):
    config = {
        "type": "scene",
        "sensor": {
            "type": "orthographic",
            "to_world": T()
            .look_at(origin=[0, 0, 1250], target=[0, 0, 0], up=[0, 1, 0])
            .scale([F / 2, F / 2, 1]),
            "near_clip": 0.1,
            "far_clip": 5000.0,
            "film": {
                "type": "hdrfilm",
                "pixel_format": "rgba",
                "width": w,
                "height": h,
                "rfilter": {"type": "gaussian", "stddev": 0.50},
            },
            "sampler": {"type": "multijitter", "sample_count": spp},
        },
        "integrator": {
            "type": "path",
            "max_depth": 7,
            "rr_depth": 4,
            "hide_emitters": True,
        },
        "sky": {
            "type": "constant",
            "radiance": {"type": "rgb", "value": [0.36, 0.39, 0.43]},
        },
        "main": rt.area_light(
            [-230, 245, 380], [0, 0, 20], [180, 175], [4.65, 4.4, 4.25]
        ),
        "fill": rt.area_light([250, 45, 180], [0, 0, 24], [56, 184], [2.5, 2.81, 3.17]),
        "rim": rt.area_light([-251, 162, 65], [0, 0, 32], [57, 132], [6.4, 6.4, 6.4]),
        "low": rt.area_light([-5, -270, 160], [0, 0, 10], [135, 28], [1.9, 1.95, 2.14]),
        "paper": {
            "type": "rectangle",
            "to_world": T().scale(1100),
            "bsdf": {
                "type": "diffuse",
                "reflectance": {"type": "rgb", "value": rt.linear("e9e9e6")},
            },
        },
    }
    for i, (name, meshes, material) in enumerate(parts):
        config["object" + str(i)] = triangles(
            i, meshes, finish(name, material, b4), not b4
        )
    return mi.load_dict(config)


def dimensions(groups, reference):
    """Measure the released solids before any camera transform."""

    def box(prefix):
        points = np.vstack(
            [o.vertices for name, o in groups.items() if name.startswith(prefix)]
        )
        return np.stack((points.min(axis=0), points.max(axis=0)))

    trigger = box("Trigger finger bar" if reference else "05_trigger")
    loop = box("Thumb loop jacket" if reference else "02_thumb")
    sleeve = box("RigidFlex slotted sleeve" if reference else "13_sleeve")
    head = box(
        "Axle rivet heads"
        if reference
        else ("11_head_cap", "12_nut_cap", "14_axle", "15_axle")
    )
    lobes = box("Lobe " if reference else ("06_right", "07_left"))
    allbody = box("")
    ribs = np.vstack([o.vertices for name, o in groups.items() if "sleeve" in name])
    mid = ribs[(ribs[:, 1] <= -41) & (ribs[:, 1] >= -59)]
    return {
        k: round(float(v), 5)
        for k, v in {
            "trigger_width": np.ptp(trigger[:, 2]),
            "trigger_depth": np.ptp(trigger[:, 0]),
            "trigger_reach": -trigger[:, 1].mean(),
            "loop_end": -loop[0, 1],
            "loop_width": np.ptp(loop[:, 2]),
            "sleeve_length": np.ptp(sleeve[:, 1]),
            "sleeve_width": np.ptp(mid[:, 2]),
            "sleeve_depth": np.ptp(mid[:, 0]),
            "head_width": np.ptp(head[:, 2]),
            "lobe_span": np.ptp(lobes[:, 0]),
            "body_height": np.ptp(allbody[:, 1]),
        }.items()
    }


def measure(path, ref):
    scene_data = tm.load_scene(path, process=False)
    bodies = {}
    for node in scene_data.graph.nodes_geometry:
        if node.startswith("Sling"):
            continue
        tr, label = scene_data.graph[node]
        bodies[node] = (
            scene_data.geometry[label].copy().apply_transform(tr).apply_scale(1000)
        )
    ax = np.vstack(
        [
            o.bounds
            for n, o in bodies.items()
            if n.startswith("Axle pins" if ref else "14_axle_screw")
        ]
    ).reshape(-1, 2, 3)
    assert np.allclose((ax[:, 0, :2].min(0) + ax[:, 1, :2].max(0)) / 2, 0, atol=0.001)
    return dimensions(bodies, ref)


def render(view, px, spp):
    yaw, field_mm, height_mm, ax, _ = VIEWS[view]
    rot = rt.rotate(yaw, 1)
    assert np.allclose(rot[:3, :3] @ rot[:3, :3].T, np.eye(3))
    meta = {
        "yaw_deg": yaw,
        "tilt_deg": 0,
        "roll_deg": 0,
        "pixels_per_mm": px,
        "sources": [],
        "axle_y_px_clean": ax * px,
        "panel_width_mm": field_mm,
        "panel_height_mm": height_mm,
        "orthographic": True,
        "spp": spp,
    }
    panels = []
    for i, f in enumerate(FILES):
        before = hashlib.sha256(f.read_bytes()).hexdigest()
        groups, hidden = parts(f, bool(i), rot)
        measures = measure(f, not i)
        shapes = [o for _, meshes, _ in groups for o in meshes]
        ends = np.vstack([m.bounds for m in shapes])
        lim = np.stack([ends.min(axis=0), ends.max(axis=0)])
        assert len(shapes) == (47 if i else 43)
        if view == "compare":
            assert (
                np.abs(lim[:, 0]).max() < field_mm / 2
                and lim[1, 1] < ax
                and lim[0, 1] > ax - height_mm
            )
        if view == "front":
            assert np.abs(lim[:, 0]).max() < field_mm / 2 and lim[0, 1] > ax - height_mm
        dz = 0.09 - lim[0, 2]
        for shape in shapes:
            shape.apply_translation([0, height_mm * 0.5 - ax, dz])
        assert before == hashlib.sha256(f.read_bytes()).hexdigest()
        meta["sources"].append(
            {
                "file": str(f.relative_to(ROOT)),
                "sha256": before,
                "included": len(shapes),
                "hidden": hidden,
                "unshifted_bounds_mm": lim.tolist(),
                "camera_matrix": rot.tolist(),
                "axle_center_px_clean": [(i + 0.5) * field_mm * px, ax * px],
                "dimensions_mm": measures,
            }
        )
        sc = scene(groups, bool(i), field_mm * px, height_mm * px, field_mm, spp)
        # Check the camera rays in projected millimeters, independently of the mesh bounds.
        cam = sc.sensors()[0]
        for u, v in [(0.0, 0.0), (1.0, 1.0)]:
            ray, _ = cam.sample_ray(0.0, 0.0, [u, v], [0.0, 0.0])
            assert np.allclose(np.asarray(ray.d).ravel(), [0.0, 0.0, -1.0])
            assert np.allclose(
                np.asarray(ray.o).ravel()[:2],
                [(u - 0.5) * field_mm, (0.5 - v) * height_mm],
                atol=1.0e-4,
            )
        rgb = np.asarray(mi.render(sc, seed=437))[:, :, :3] * 1.135
        k = 0.73
        rgb = np.minimum(rgb, k) + (1 - k) * (
            1 - np.exp(-np.maximum(rgb - k, 0) / (1 - k))
        )
        panels.append(
            np.array(
                mi.Bitmap(np.ascontiguousarray(rgb)).convert(
                    mi.Bitmap.PixelFormat.RGB, mi.Struct.Type.UInt8, True
                )
            )
        )
        print(view, i, len(shapes), measures, flush=True)
    return np.concatenate(panels, axis=1), meta


def write(target, view, rgb, meta):
    clean = target / (view + ".jpg")
    mi.Bitmap(np.ascontiguousarray(rgb)).write(str(clean), quality=98)
    h, w = rgb.shape[:2]
    k = meta["pixels_per_mm"]
    top = round(w * 0.070)
    foot = round(w * 0.049)
    H = top + h + foot
    fig = plt.figure(figsize=(w / 155, H / 155), dpi=155, facecolor=PAPER)
    a = fig.add_axes([0, 0, 1, 1], xlim=[0, w], ylim=[H, 0])
    a.set_axis_off()
    a.imshow(rgb, extent=[0, w, top + h, top], interpolation="none", aspect="auto")

    def label(x, y, s, size=13, c=INK, weight="normal", align="left"):
        a.text(
            x,
            y,
            s,
            fontsize=size * w / 1760,
            va="center",
            ha=align,
            color=c,
            fontweight=weight,
        )

    for i, item in enumerate(meta["sources"]):
        x = (i + 0.5) * w / 3
        m = item["dimensions_mm"]
        sub = {
            "compare": (
                "Reconstruction" if not i else "Previous" if i == 1 else "Revised stem"
            ),
            "front": f"Trigger   {m['trigger_width']:.1f} mm wide",
            "side": f"Coil   {m['sleeve_depth']:.1f} mm deep",
        }[view]
        label(x, top * 0.34, NAMES[i], 17.4, [INK, SLATE, ACCENT][i], "bold", "center")
        label(x, top * 0.72, sub, 11.7, SLATE, "normal", "center")
        if i:
            a.plot([i * w / 3] * 2, [0, top + h], color=PAPER, lw=1.45)
            a.plot([i * w / 3] * 2, [0.17 * top, 0.82 * top], color="#ced6da", lw=0.85)
    y = top + h + foot * 0.50
    start = 0.032 * w
    span = k * (20 if view != "side" else 10)
    a.plot([start, start + span], [y, y], lw=1.6, color=INK, solid_capstyle="butt")
    for x in [start, start + span]:
        a.plot([x, x], [y - 0.1 * foot, y + 0.1 * foot], lw=1.3, color=INK)
    label(start + span + 0.012 * w, y, f"{span // k} mm", 11.9, INK, "bold")
    label(
        0.967 * w,
        y,
        "Released   /   Shared scale   /   Axles aligned   /   Webbing hidden",
        11.1,
        SLATE,
        "normal",
        "right",
    )
    meta.update(
        {
            "labelled_width_px": w,
            "labelled_height_px": H,
            "axle_y_px": top + meta["axle_y_px_clean"],
            "scale_bar_px": span,
        }
    )
    fig.savefig(target / f"{view}.png", dpi=155)
    fig.savefig(
        target / f"{view}.pdf",
        dpi=155,
        metadata={"Title": "Z4 .3 reconstruction and two B4 stem profiles"},
    )
    plt.close(fig)
    (target / f"{view}.json").write_text(json.dumps(meta, indent=2) + "\n")


def sheet(out):
    """Place the registered beauty shot and dimensions on an A4 sheet."""
    records = {key: json.loads((out / f"{key}.json").read_text()) for key in VIEWS}
    ref = records["compare"]["sources"]
    dims = [item["dimensions_mm"] for item in ref]
    for entry in records.values():
        for j, item in enumerate(entry["sources"]):
            path = ROOT / item["file"]
            assert hashlib.sha256(path.read_bytes()).hexdigest() == item["sha256"]
            assert item["dimensions_mm"] == dims[j]
            assert item["camera_matrix"] == entry["sources"][0]["camera_matrix"]
            assert item["axle_center_px_clean"][1] == entry["axle_y_px_clean"]
            assert item["included"] == (47 if j else 43)
        assert (
            entry["orthographic"] and entry["tilt_deg"] == 0 and entry["roll_deg"] == 0
        )
    fig = plt.figure(figsize=(210 / 25.4, 297 / 25.4), facecolor=PAPER)
    a = fig.add_axes([0, 0, 1, 1], xlim=(0, 210), ylim=(297, 0))
    a.set_axis_off()

    def label(x, y, s, pt=8.8, color=INK, bold=False, align="left"):
        a.text(
            x,
            y,
            s,
            va="center",
            ha=align,
            fontsize=pt,
            color=color,
            weight="bold" if bold else "normal",
        )

    def line(y, x0=12, x1=198):
        a.plot([x0, x1], [y, y], color="#bdcbd3", lw=0.55)

    label(12, 10.4, "BLOCKDIAMOND    /    B4    /    BLUE .3", 8.9, BLUE, True)
    label(198, 10.4, "10   /   STEM AND TRIGGER", 8.9, INK, True, "right")
    line(15)
    label(11.7, 25.1, "A 48 mm trigger and a longer thumb loop", 17.7, INK, True)
    label(
        12,
        34.5,
        "Released models share the same scale and axle height. The Z4 reconstruction excludes its webbing.",
        8.55,
        SLATE,
    )
    rgb = plt.imread(out / "compare.jpg")
    w = 150.0
    h = w * rgb.shape[0] / rgb.shape[1]
    x = (210 - w) / 2
    for i, title in enumerate(("Z4 reference", "B4 study 09", "B4 study 10")):
        label(
            x + w * (i + 0.5) / 3,
            43.4,
            title,
            9.5,
            (INK, SLATE, ACCENT)[i],
            True,
            "center",
        )
    y = 48.0
    a.imshow(rgb, extent=[x, x + w, y + h, y], aspect="auto")
    for i in (1, 2):
        u = x + w * i / 3
        a.plot([u, u], [y, y + h], lw=1.6, color=PAPER)
    f = records["compare"]
    scaled = w / (3 * f["panel_width_mm"])
    axle = y + scaled * f["axle_y_px_clean"] / f["pixels_per_mm"]
    label(x - 3, axle, "Axles", 7.6, SLATE, False, "right")
    a.plot(
        [x - 2, x + w],
        [axle, axle],
        color=SLATE,
        ls=(0, (2.0, 3.0)),
        alpha=0.55,
        lw=0.45,
    )
    bx = 190.0 - 20 * scaled
    by = y + h - 4
    a.plot([bx, 190.0], [by, by], color=INK, lw=1.05)
    for stop in (bx, 190.0):
        a.plot([stop, stop], [by - 1, by + 1], color=INK, lw=0.85)
    label((bx + 190) / 2, by - 3.8, "20 mm", 7.4, INK, True, "center")
    top = 194.0
    line(top - 4)
    label(12, top + 1, "Released geometry", 10.6, INK, True)
    for x, title in [
        (103, "Z4 .3"),
        (134, "Study 09"),
        (164, "Study 10"),
        (197, "10 − Z4"),
    ]:
        label(x, top + 1, title, 8.6, ACCENT if x == 164 else INK, True, "right")
    lines = [
        ("Trigger width", "trigger_width"),
        ("Trigger depth", "trigger_depth"),
        ("Axles to trigger midpoint", "trigger_reach"),
        ("Spiral width", "sleeve_width"),
        ("Spiral depth", "sleeve_depth"),
        ("Spiral length", "sleeve_length"),
        ("Axles to loop end", "loop_end"),
        ("Loop width", "loop_width"),
        ("Open lobe span", "lobe_span"),
        ("Across axle ends", "head_width"),
        ("Height without webbing", "body_height"),
    ]
    for i, (title, k) in enumerate(lines):
        row = top + 8.8 + 5.80 * i
        line(row - 2.90)
        label(12, row, title, 8.25, INK)
        for j, x in enumerate((103, 134, 164)):
            label(
                x,
                row,
                f"{dims[j][k] + 1.0e-7:.2f}",
                8.45,
                ACCENT if j == 2 else INK,
                j == 2,
                "right",
            )
        d = round(dims[2][k] + 1.0e-7, 2) - round(dims[0][k] + 1.0e-7, 2)
        label(
            197,
            row,
            "0.00" if abs(d) < 0.005 else f"{d:+.2f}",
            8.35,
            SLATE,
            False,
            "right",
        )
    line(264)
    label(
        12,
        270.5,
        "Dimensions in mm from the meshes. Spiral width and depth cover the active turns, clear of both cuffs.",
        8.15,
        SLATE,
    )
    label(
        12,
        276.8,
        "The 10.73 mm of extra height comes from the larger B4 head above the axles. The loop ends align.",
        8.15,
        SLATE,
    )
    line(282.5)
    label(
        12,
        288.6,
        "Unprinted souvenir. Never use for climbing or load support.",
        8.2,
        INK,
        True,
    )
    label(198, 288.6, "CAD STUDY    /    10", 8.1, BLUE, True, "right")
    fig.savefig(
        out / "study.pdf",
        dpi=215,
        metadata={"Title": "B4 Study 10 · Stem and trigger dimensions"},
    )
    fig.savefig(out / "study.png", dpi=178)
    plt.close(fig)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("views", nargs="*", default=list(VIEWS))
    p.add_argument("--pilot", action="store_true")
    p.add_argument("--sheet-only", action="store_true")
    p.add_argument("--spp", type=int)
    p.add_argument("--threads", type=int, default=5)
    args = p.parse_args()
    out = TARGET / "pilot" if args.pilot else TARGET
    out.mkdir(parents=True, exist_ok=True)
    rt.dr.set_thread_count(args.threads)
    for view in [] if args.sheet_only else args.views:
        if view not in VIEWS:
            p.error(view)
        px = VIEWS[view][-1]
        write(
            out,
            view,
            *render(
                view,
                max(3, px // 2) if args.pilot else px,
                args.spp or (4 if args.pilot else 100),
            ),
        )
    if all((out / f"{v}.json").exists() for v in VIEWS):
        sheet(out)


if __name__ == "__main__":
    main()
