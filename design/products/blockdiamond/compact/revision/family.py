"""One B4 build graph. The size specification enters at the lobe pair."""

import json
from dataclasses import asdict
from pathlib import Path

import matplotlib as mpl
import numpy as np
from PIL import Image

from design.components.hardware import wire

from . import bench, family_checks, head_checks, model, package, printing, viewer
from .specs import STROKE

PRODUCTION = ("frame", "grip", "guard", "lobes")


def kit_data(spec, output, jobs):
    common = output / "shared"
    root = output / spec.key
    parts = {}
    for path in (common, root):
        for filename, part in json.loads((path / "parts.json").read_text()).items():
            if not part["sample"]:
                parts[filename] = {**part, "set": path.name}
    assert sum(q["qty"] for q in parts.values()) == 14
    metrics = head_checks.dimensions(spec)
    # Distinguish the swept blue/red/orange tread from the fixed end caps.
    closed = model.build(1, spec=spec)[0]
    cap = (
        max(
            abs(item.geom.bounding_box()[j])
            for item in closed
            if item.label.endswith("_cap")
            for j in (0, 3)
        )
        * 2
    )
    metrics["closed_head_including_plates_mm"] = round(
        max(cap, metrics["lobe_span_mm"][1]), 3
    )
    files = {
        key: str(
            Path(spec.key if key == "lobes" else "shared")
            / "plates"
            / jobs[key]["file"]
        )
        for key in PRODUCTION
    }
    est = None
    if "seconds" in jobs["guard"]:
        est = {
            "seconds": sum(jobs[k]["seconds"] for k in PRODUCTION),
            "grams": round(sum(jobs[k]["grams"] for k in PRODUCTION), 3),
        }
    return {
        "family": "BlockDiamond B4 Study 12",
        "spec": asdict(spec),
        "parts": parts,
        "plate_paths_from_kit_root": files,
        "lobe_material": jobs["lobes"]["material"],
        "slicer_estimate": est,
        "geometry": metrics,
        "hardware": {
            "screws": "2 × #6-32 × 2 in round heads",
            "nuts": "2 × #6-32 plain hex",
            "rings": "4 × 11 mm ID, 1 mm section",
            "wire_diameter_mm": wire.WIRE,
            "wire_blanks_mm": [wire.BLANK] * 4,
            "crimp_tubes": "6 × #2",
        },
        "physical_fit_verified": False,
    }


def guide_text(kits):
    rows = []
    for kit in kits:
        spec = kit["spec"]
        label = spec["label"] + " " + spec["size"]
        metrics = kit["geometry"]
        opened, closed = metrics["lobe_span_mm"]
        estimate = kit["slicer_estimate"]
        duration = "Unsliced"
        if estimate:
            hours, minutes = divmod(round(estimate["seconds"] / 60), 60)
            duration = f"{hours} h {minutes:02d} min · {estimate['grams']:.2f} g"
        rows.append(
            f"| {label} | {kit['lobe_material']} | {opened:.2f} → {closed:.2f} | {spec['sweep']:.2f}° | {duration} |"
        )
    return (
        """# BlockDiamond B4 · Study 12

**Tabletop souvenirs only. Never use these models for climbing or load support.**

Open `family.html` to inspect the parts and motion. The size folders in this archive contain the corresponding kits. Each kit includes a four-page bench guide and a wire template. Print the PDF at 100% and check the 50 mm line.

## One cam

1. Use Frame, Grip and Guard in `shared/plates`. These three projects supply ten PETG parts.
2. Choose one color folder. Print its Lobes project once. Keep both 06 and both 07 lobes together.
3. Follow that folder's `bench.pdf`. Keep the loop off until all six crimps are complete.

The Fit and Loop projects are optional. The STL files are alternatives to the 3MF projects. The editable projects specify the A1, 0.4 mm nozzle, textured PEI, orientation, supports and brim.

| Size | Lobe material | Lobe span in mm, released → pulled | Rotation | Four-plate estimate |
|---|---|---:|---:|---:|
"""
        + "\n".join(rows)
        + f"""

## Shared parts

One white frame includes the routing plate. Four identical white half-axles carry the lobes. The black parts are the two end plates, trigger, spiral cover and thumb loop. Each assembled cam needs its own ten-piece set. For a batch of three cams, print all three common projects three times and each lobe project once.

The split diamond marks the common thumb loop. The lobe color and outline identify the size. The same two 2-inch screws, nuts, four O-rings and wire marks work across the family in CAD. Each kit lists the hardware and dimensions in `kit.json`.

## Fit checks

Use only matched Study 12 parts. Check the guide windows and trigger catches. Test every lobe for free rotation and ring return before wiring. On Red, both wire entries are straight. Remove any loose plastic without enlarging the holes. At full pull the common nut plate spans 21.84 mm, slightly more than the 21.66 mm Red lobes.

Dry-fit the loop to the 27.66 mm insertion mark. The two stop pads meet the trigger at a nominal {STROKE:.2f} mm of pull. If any lobe stops first, release the trigger. Keep glue on the last 15 mm of the tip and off the moving surfaces.

The common parts fit all three sizes in the model. Real print tolerance, comfort, friction, spring force and fatigue still need bench tests. A wired, glued assembly is permanent. Use a loose set to check interchangeability before final assembly.
"""
    )


def lineup(output, specs, kits):
    """Draw the built assemblies at one common scale and the enlarged heads at another."""
    from matplotlib import pyplot as plt

    n = len(specs)
    mpl.rcParams.update({"font.family": "DejaVu Sans"})
    fig = plt.figure(figsize=(12.4, 1.15 + 2.66 * n), dpi=140, facecolor="#f7f9fb")
    ax = fig.add_axes([0, 0, 1, 1], xlim=(0, 1240), ylim=(115 + 266 * n, 0))
    ax.axis("off")

    def label(x, y, t, fs=11, color="#19334a", bold=False):
        ax.text(
            x,
            y,
            t,
            va="center",
            fontsize=fs,
            color=color,
            weight="bold" if bold else "normal",
        )

    def picture(path, x, y, w):
        with Image.open(path) as im:
            ax.imshow(
                np.asarray(im),
                extent=(x, x + w, y + w * im.height / im.width, y),
                aspect="auto",
                interpolation="lanczos",
            )

    label(28, 32, "BlockDiamond   /   B4", 20, bold=True)
    label(
        28,
        68,
        "Study 12     ·     Ten shared pieces and four size-specific lobes",
        11,
        "#456077",
    )
    label(941, 36, "Head detail", 14, bold=True)
    label(941, 65, "Same scale across sizes", 10, "#456077")
    for i, (spec, kit) in enumerate(zip(specs, kits, strict=True)):
        y = 88 + i * 266
        ax.plot([28, 1212], [y, y], color="#becdd8", lw=0.75)
        ax.plot([916, 916], [y + 12, y + 254], color="#ccd7df", lw=0.6)
        art = output / spec.key / "art"
        label(28, y + 46, spec.label, 15, bold=True)
        label(
            28,
            y + 88,
            spec.size,
            24,
            color={"red": "#b62b39", "orange": "#b24b0d", "blue": "#1555b4"}[spec.key],
            bold=True,
        )
        label(28, y + 154, "Lobe span", 10, "#456077")
        a, b = kit["geometry"]["lobe_span_mm"]
        label(28, y + 177, f"{a:.2f} mm open", 10, bold=True)
        label(28, y + 199, f"{b:.2f} mm pulled", 10)
        picture(art / "whole-open.webp", 146, y + 8, 760)
        picture(art / "head-open.webp", 925, y + 18, 292)
        label(
            943,
            y + 239,
            f"{spec.sweep:.2f}° rotation    /    {STROKE:.2f} mm pull",
            10,
            bold=True,
        )
    fig.savefig(output / "lineup.png")
    plt.close(fig)


def publish_kits(output, specs, jobs):
    """Use the same poses, plate metadata and cable marks for every deliverable."""
    kits = []
    for spec in specs:
        jobset = {**jobs["shared"], **jobs[spec.key]}
        kit = kit_data(spec, output, jobset)
        kits.append(kit)
        family_checks.write(output / spec.key / "kit.json", kit)
        bench.guide(output / spec.key, output / "shared", spec, jobset)
    lineup(output, specs, kits)
    (output / "README.md").write_text(guide_text(kits))
    return package.run_family(output, specs)


def build(output, specs, slicer=None, spp=None):
    output = Path(output)
    specs = list(specs)
    report = family_checks.contract(specs)
    jobs = printing.run_family(output, specs, slicer)
    for spec in specs:
        for name, t in (("open", 0.0), ("closed", 1.0)):
            model.export(name, model.build(t, spec=spec), output / spec.key)
    if slicer:
        family_checks.check_plates(output, specs)
    report["trial_sliced"] = bool(slicer)
    family_checks.write(output / "family-checks.json", report)
    viewer.write_family(output, specs)
    if spp:
        from . import render

        render.family(output, specs, spp)
    else:
        from . import preview

        preview.family(output, specs)
    return publish_kits(output, specs, jobs)
