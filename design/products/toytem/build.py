"""Build complete kits, color-specific sets and one common batch from the same CAD."""

import json
from dataclasses import asdict
from hashlib import sha256
from html import escape
from pathlib import Path
from urllib.parse import quote

from design.components.hardware import wire
from shared.cams.paths import ROOT

from . import printing, setup, viewer
from .assemblies.cam import Toytem
from .interfaces import FACE, GAP
from .parts import spring
from .specs import SIZES, VERSION

OUTPUT = ROOT / "build/toytem" / f"v{VERSION}"
HERE = Path(__file__).parent


def folder(cam):
    return f"{cam.spec.size}-{cam.spec.name.lower()}"


def kit_data(cam):
    """Report actual print memberships separately from geometry identity."""

    plan = printing.plate_spec(cam)
    parts = []
    for n, (name, color, _, support) in enumerate(cam.print_parts(), 1):
        materials = [plan.accent if n in plan.accent_ids else color]
        if n == 1:
            materials.append(cam.spec.name.lower())
        if n == cam.logo_part:
            materials.append("white")
        parts.append(
            {
                "id": n,
                "name": name,
                "filaments": materials,
                "split_filaments": materials,
                "support": support,
                "shared_geometry": n in cam.shared_ids,
                "print_set": "shared" if n in printing.SHARED_PARTS else "sized",
                "spare": n in (12, 13),
            }
        )
    return {
        "title": cam.title,
        "spec": asdict(cam.spec),
        "parts": parts,
        "span_mm": {
            "open": float(cam.pair_span(0, 0, 1)),
            "pulled": float(cam.pair_span(1, 0, 1)),
        },
        "travel_mm": cam.STROKE,
        "tilt_deg": cam.MAX_TILT,
        "preload_deg": spring.PRELOAD,
        "spring": asdict(cam.spring_spec),
        "force_model": {
            "modulus_mpa": 1700,
            "pull_mm": [0, cam.STROKE / 2, cam.STROKE],
            "ideal_newtons": spring.ideal_trigger_force(
                cam.spring_spec, [0, cam.STROKE / 2, cam.STROKE], modulus_mpa=1700
            )
            .round(5)
            .tolist(),
        },
        "frame": asdict(cam.frame_spec),
        "logo_depth_mm": cam.grip.LOGO_DEPTH,
        "logo_field_mm": {
            "diameter": 2 * cam.grip.LOGO_R,
            "recess": cam.grip.LOGO_RECESS,
        },
        "shoulder_key_mm": asdict(cam.grip.SHOULDER),
        "trigger_brim": False,
        "logo_part": cam.logo_part,
        "cap_part": 16,
        "screw_plug_mm": asdict(cam.grip.CAP),
        "cap_brim": False,
        "order": list(plan.groups.values()),
        "wire_diameter_mm": wire.WIRE,
        "crimp_centers_mm": {
            "inner": cam.crimp_spacing(0),
            "outer": cam.crimp_spacing(1),
        },
        "axle_mm": {
            "bearing_span": 2 * FACE,
            "total_endplay": 8 * GAP,
            "outer_span": round(cam.axle_spec.span, 3),
            "head_recess": round(cam.axle_spec.head_depth, 3),
            "nut_recess": round(cam.axle_spec.nut_depth, 3),
            "head_rim_diameter": 2 * cam.axle_spec.head_radius,
            "nut_rim_diameter": 2 * cam.axle_spec.nut_radius,
        },
        "hardware": {
            "axle_screw": "#6-32 x 2 in",
            "trigger_screws": f"{cam.trigger_screw_count} x #6-32 x 3/8 in",
            "nuts": 1 + cam.trigger_screw_count,
            "crimp_tubes": 8,
        },
    }


def link(root, path, title):
    return f'<a href="{quote(str(path.relative_to(root)))}">{escape(title)}</a>'


def panel(out, cam, files, data):
    state = data["span_mm"]
    links = "".join(
        link(out, files[key], label)
        for key, label in [
            ("kit", "Complete A1 kit"),
            ("fit", "Spring fit check"),
            ("sized", "Frame + 4 lobes"),
            ("stls", "STLs"),
            ("plate", "Plate map"),
            ("bench", "A4 setup"),
            ("manifest", "Parts list"),
        ]
    )
    if "red-springs" in files:
        links += link(out, files["red-springs"], "Red springs kit")
        links += link(out, files["spring-map"], "Red spring map")
    return f"""<article style="--accent:{cam.spec.color}">
      <h2>{escape(cam.spec.name)} <span>{cam.spec.size}</span></h2>
      <div class="span">{state["pulled"]:.2f}–{state["open"]:.2f} <small>mm</small></div>
      <p>Unloaded CAD span</p>
      <nav>{links}</nav>
    </article>"""


def build(cams, destination=OUTPUT):
    """Build the selected sizes from a single family definition."""
    out = Path(destination)
    out.mkdir(parents=True, exist_ok=True)
    cams = tuple(cams)
    if not cams:
        raise ValueError("Select at least one Toytem size.")
    shared = printing.export_shared(cams[0], out)
    panels = []
    outputs = list(shared.values())
    for cam in cams:
        size_dir = out / folder(cam)
        size_dir.mkdir(exist_ok=True)
        files = printing.export(cam, size_dir)
        data = kit_data(cam)
        if "red-springs" in files:
            alternate = printing.plate_spec(cam, "red-springs")
            data["alternate_plate"] = {
                "project": files["red-springs"].name,
                "red_parts": sorted(alternate.accent_ids),
                "order": list(alternate.groups.values()),
            }
        files["manifest"] = size_dir / "kit.json"
        files["manifest"].write_text(json.dumps(data, indent=2) + "\n")
        files["bench"] = size_dir / "bench.pdf"
        setup.build(cam, files["bench"])
        panels.append(panel(out, cam, files, data))
        outputs.extend(files.values())
        print(f"{cam.title} · {size_dir}", flush=True)
    # Always compare the complete family, including on a single-kit rebuild.
    family = viewer.build([Toytem(s) for s in SIZES.values()], out / "family.html")
    outputs.append(family)
    index = out / "index.html"
    common = "".join(
        link(out, shared[key], label)
        for key, label in (
            ("shared", "Shared A1 plate"),
            ("shared_stls", "Shared STLs"),
            ("trigger", "Trigger only"),
            ("axle", "Axle only · 04 + 05"),
        )
    )
    grip = cams[0].grip
    template = (
        (HERE / "index.html.in")
        .read_text()
        .replace("{{VERSION}}", f"V{VERSION}")
        .replace("{{LOGO_DIAMETER}}", f"{2 * grip.LOGO_R:g}")
        .replace("{{LOGO_RECESS}}", f"{grip.LOGO_RECESS:.2f}")
    )
    index.write_text(
        template.replace("<!-- KITS -->", "".join(panels)).replace(
            "<!-- SHARED -->", common
        )
    )
    outputs.append(index)
    (out / "SHA256SUMS").write_text(
        "".join(
            f"{sha256(p.read_bytes()).hexdigest()}  {p.relative_to(out)}\n"
            for p in sorted(outputs)
        )
    )
    print(index)
    return index
