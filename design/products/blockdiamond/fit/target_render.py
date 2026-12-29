"""Compare the released .3 target with the reference and the Study 10 kit.

Run after fit.render and fit.target. Reuse the registered reference and kit
crops, and render the target with the very same camera and light rig.
"""

import json
from hashlib import sha256

import numpy as np

from . import render as r
from . import target as t


def target_panel(entry):
    yaw = entry["yaw_deg"]
    matrix = r.rt.rotate(yaw, 1)
    file = t.OUT / "open.glb"
    report = json.loads((t.OUT / "target.json").read_text())
    assert sha256(file.read_bytes()).hexdigest() == report["sha256"]
    groups, _ = r.parts(file, True, matrix)
    shapes = [o for _, meshes, _ in groups for o in meshes]
    bounds = np.vstack([o.bounds for o in shapes])
    lim = np.stack((bounds.min(axis=0), bounds.max(axis=0)))
    assert len(shapes) == 33
    for name, meshes, props in groups:
        # The target GLB already carries linear colors on both source groups.
        # Restore the B4 flat normals on the hand parts in the shared rig.
        if any(name.startswith(q) for q in ("0", "1")):
            for o in meshes:
                o.unmerge_vertices()
    k = entry["pixels_per_mm"]
    field, h = entry["panel_width_mm"], entry["panel_height_mm"]
    axis = entry["axle_y_px_clean"] / k
    assert (
        np.abs(lim[:, 0]).max() < field / 2
        and lim[1, 1] < axis
        and lim[0, 1] > axis - h
    )
    for o in shapes:
        o.apply_translation([0, h / 2 - axis, 0.09 - lim[0, 2]])
    sc = r.scene(groups, False, field * k, h * k, field, entry["spp"])
    rgb = np.asarray(r.mi.render(sc, seed=437))[:, :, :3] * 1.135
    knee = 0.73
    rgb = np.minimum(rgb, knee) + (1 - knee) * (
        1 - np.exp(-np.maximum(rgb - knee, 0) / (1 - knee))
    )
    image = np.array(
        r.mi.Bitmap(np.ascontiguousarray(rgb)).convert(
            r.mi.Bitmap.PixelFormat.RGB, r.mi.Struct.Type.UInt8, True
        )
    )
    return image, {
        "file": str(file.relative_to(r.ROOT)),
        "sha256": report["sha256"],
        "included": len(shapes),
        "hidden": [],
        "unshifted_bounds_mm": lim.tolist(),
        "camera_matrix": matrix.tolist(),
        "dimensions_mm": report["dimensions_mm"],
        "role": "Static head target only",
    }


def main():
    r.rt.dr.set_thread_count(9)
    entry = json.loads((r.TARGET / "compare.json").read_text())
    assert (
        entry["orthographic"]
        and entry["yaw_deg"] == -60
        and not entry["tilt_deg"]
        and not entry["roll_deg"]
    )
    for i in (0, 2):
        item = entry["sources"][i]
        assert (
            sha256((r.ROOT / item["file"]).read_bytes()).hexdigest() == item["sha256"]
        )
    current = r.plt.imread(r.TARGET / "compare.jpg")
    reference, _, kit = np.split(current, 3, axis=1)
    panel, rec = target_panel(entry)
    assert panel.shape == kit.shape == reference.shape
    records = [entry["sources"][0], entry["sources"][2], rec]
    for i, p in enumerate(records):
        assert p["camera_matrix"] == records[0]["camera_matrix"]
        p["axle_center_px_clean"] = [(i + 0.5) * kit.shape[1], entry["axle_y_px_clean"]]
    assert (
        records[2]["dimensions_mm"]["lobe_span"]
        == records[0]["dimensions_mm"]["lobe_span"]
    )
    entry["sources"] = records
    entry["source_crops"] = {
        "file": "art/compare.jpg",
        "sha256": sha256((r.TARGET / "compare.jpg").read_bytes()).hexdigest(),
        "indices": [0, 2],
    }
    layout(np.concatenate([reference, kit, panel], axis=1), entry)


def layout(rgb, entry):
    h, w = rgb.shape[:2]
    k = entry["pixels_per_mm"]
    top, foot = 166, 210
    H = top + h + foot
    fig = r.plt.figure(figsize=(w / 150, H / 150), dpi=150, facecolor=r.PAPER)
    a = fig.add_axes([0, 0, 1, 1], xlim=[0, w], ylim=[H, 0])
    a.set_axis_off()
    a.imshow(rgb, extent=[0, w, top + h, top], interpolation="none", aspect="auto")

    def text(x, y, txt, sz=17, color=r.INK, bold=False, align="center"):
        a.text(
            x,
            y,
            txt,
            fontsize=sz,
            ha=align,
            va="center",
            color=color,
            weight="bold" if bold else "normal",
        )

    headers = [
        ("Z4 .3", "Reference reconstruction", r.INK),
        ("B4  /  Study 10", "Printable prototype", r.BLUE),
        ("B4  /  .3 target", "Static concept only", r.ACCENT),
    ]
    for i, (name, role, c) in enumerate(headers):
        u = w * (i + 0.5) / 3
        text(u, 55, name, 22, c, True)
        text(u, 115, role, 16.5, r.SLATE)
        if i:
            a.plot([i * w / 3] * 2, [12, H - 89], color="#e4e7e9", lw=1.25)
        dims = entry["sources"][i]["dimensions_mm"]
        text(u, top + h + 42, f"{dims['lobe_span']:.1f} mm open span", 19, c, True)
        text(
            u,
            top + h + 96,
            f"{dims['head_width'] + 0.00001:.1f} mm across axle ends",
            14.8,
            r.SLATE,
        )
    y = H - 41
    a.plot([44, w - 44], [y - 39, y - 39], color="#bccbd4", lw=0.8)
    a.plot([50, 50 + 20 * k], [y, y], color=r.INK, lw=1.5)
    for i in [50, 50 + 20 * k]:
        a.plot([i, i], [y - 9, y + 9], color=r.INK, lw=1.3)
    text(50 + 20 * k + 20, y, "20 mm", 14.1, r.INK, True, "left")
    text(
        w - 45,
        y,
        "Released    /    Axles aligned    /    Same scale    /    Webbing hidden",
        14.5,
        r.SLATE,
        False,
        "right",
    )
    entry.update(
        labelled_width_px=w,
        labelled_height_px=H,
        axle_y_px=top + entry["axle_y_px_clean"],
        scale_bar_px=20 * k,
    )
    for ext in ("png", "pdf"):
        fig.savefig(t.OUT / f"comparison.{ext}", dpi=150)
    r.plt.close(fig)
    (t.OUT / "comparison.json").write_text(json.dumps(entry, indent=2) + "\n")


if __name__ == "__main__":
    main()
