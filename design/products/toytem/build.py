"""Build complete kits, color-specific sets and one common batch from the same CAD."""

import json
from dataclasses import asdict
from hashlib import sha256
from html import escape
from pathlib import Path
from urllib.parse import quote

from cams.Toytem.src.v3 import bench
from design.components.hardware import wire
from shared.cams.paths import ROOT

from . import printing, viewer
from .assemblies.cam import Toytem
from .parts import spring
from .specs import SIZES, VERSION

OUTPUT = ROOT / "build/toytem" / f"v{VERSION}"
HERE = Path(__file__).parent


def folder(cam):
    return f"{cam.spec.size}-{cam.spec.name.lower()}"


def kit_data(cam):
    """Report actual print memberships separately from geometry identity."""

    parts = []
    for n, (name, color, _, support) in enumerate(cam.print_parts(), 1):
        materials = [color]
        if n == 1:
            materials.append(cam.spec.name.lower())
        if n == 16:
            materials.append("white")
        parts.append(
            {
                "id": n,
                "name": name,
                "filaments": materials,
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
        "wire_diameter_mm": wire.WIRE,
        "crimp_centers_mm": {
            "inner": cam.crimp_spacing(0),
            "outer": cam.crimp_spacing(1),
        },
        "hardware": {
            "axle_screw": "#6-32 x 2 in",
            "trigger_screws": "2 x #6-32 x 3/8 in",
            "nuts": 3,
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
    """Build one or more sizes without overwriting the archived V3.10 release."""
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
            data["alternate_plate"] = {
                "project": files["red-springs"].name,
                "red_parts": [6, 7, 12, 13],
                "order": list(printing.plate_spec(cam, "red-springs").groups.values()),
            }
        files["manifest"] = size_dir / "kit.json"
        files["manifest"].write_text(json.dumps(data, indent=2) + "\n")
        files["bench"] = size_dir / "bench.pdf"
        bench.build(cam, files["bench"])
        panels.append(panel(out, cam, files, data))
        outputs.extend(files.values())
        print(f"{cam.title} · {size_dir}", flush=True)
    # Always compare the complete family, including on a single-kit rebuild.
    family = viewer.build([Toytem(s) for s in SIZES.values()], out / "family.html")
    outputs.append(family)
    index = out / "index.html"
    common = link(out, shared["shared"], "Shared A1 plate") + link(
        out, shared["shared_stls"], "Shared STLs"
    )
    template = (
        (HERE / "index.html.in").read_text().replace("{{VERSION}}", f"V{VERSION}")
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
