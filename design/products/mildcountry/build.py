"""Build size-specific kits and bench data from one assembly instance."""

import json
from base64 import b64encode
from dataclasses import asdict
from html import escape
from pathlib import Path
from urllib.parse import quote

from design.components.hardware import wire
from design.products.mildcountry import finger_fit, printing, viewer
from design.products.mildcountry.assemblies.cam import MildCountry
from design.products.mildcountry.parts import cover, head, trigger, wires
from design.products.mildcountry.specs import VERSION


def folder(spec):
    return f"{spec.size}-{spec.accent.lower()}"


def kit_data(cam):
    """Supply and placement data are computed from the same routes as the viewer."""
    parts = [
        {
            "id": n,
            "name": item.name,
            "shared": n in printing.SHARED_PARTS,
            "filaments": [color for _, color, _ in cam.materials(n)],
        }
        for n, item in enumerate(cam.build(), 1)
    ]
    routes = {}
    for name, path in cam.paths(0):
        marks, length = wire.marks(path)
        routes[name] = {
            "marks_mm": marks.round(3).tolist(),
            "routed_mm": round(float(length), 3),
        }
    return {
        "title": cam.title,
        "spec": asdict(cam.spec),
        "trigger_span_mm": 2 * (trigger.PAD_END + trigger.TIP_RADIUS),
        "trigger_window_offset_mm": trigger.WINDOW_X,
        "bridge_cover": {
            "part": 14,
            "diameter_mm": 2 * cover.RIM,
            "height_above_bridge_mm": cover.FACE,
            "insertion_mm": cover.DEPTH,
            "radial_squeeze_mm": cover.GRIP,
        },
        "wire_port_offset_mm": wires.LEVEL,
        "outer_flare_to_tip_mm": round(finger_fit.shelf(), 3),
        "axle_length_mm": 2 * head.FIT.tip_end,
        "hook_overlap_mm": head.FIT.hook_overlap,
        "cap_takeup_mm": head.FIT.catch_clearance,
        "plate_waist_mm": [head.WEB_WIDTH, head.WEB_THICKNESS],
        "travel_mm": round(cam.spec.travel, 3),
        "upper_stop_mm": cam.joint.stop,
        "lower_stop_mm": round(cam.spec.lower_stop, 3),
        "pilot_mm": round(cam.joint.length, 3),
        "printed": parts,
        "screw_seat_mm": cam.joint.head_seat,
        "nut_seat_mm": round(cam.joint.nut_seat, 3),
        "nut_to_stop_mm": round(cam.joint.nut_seat - cam.spec.lower_stop, 3),
        "hardware": [p.name for p in cam.hardware()],
        "wire_diameter_mm": wire.WIRE,
        "wire_blank_mm": wire.BLANK,
        "wires": routes,
        "crimp_tubes": 2 * len(routes),
        "return_rings": len(routes),
        "ring_section_mm": head.RING_D,
    }


def guide(cam, data, projects):
    """Render per-size wire marks and instructions next to the print files."""
    links = {
        "by_color": "By color",
        "single": "One plate",
        "stls": "14 STLs",
        "sized": "5 size-specific parts",
    }
    downloads = " · ".join(
        f'<a href="{quote(path.name)}">{links[k]}</a>' for k, path in projects.items()
    )
    marks = "".join(
        f"<tr><th>{name.title()}</th>"
        + "".join(f"<td>{m:.1f}</td>" for m in row["marks_mm"])
        + "</tr>"
        for name, row in data["wires"].items()
    )
    parts = "".join(
        f"<tr><td>{p['id']:02}</td><th>{p['name']}</th><td>{'Shared' if p['shared'] else cam.spec.accent}</td><td>{', '.join(p['filaments'])}</td></tr>"
        for p in data["printed"]
    )
    label = f"V{VERSION} · Physical fit untested"
    return f"""<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(cam.title)} · Bench guide</title>
<style>
body{{font:16px/1.45 system-ui,sans-serif;color:#16343d;max-width:800px;margin:32px auto;padding:0 18px}}
a{{color:#006860}}h1,h2{{letter-spacing:-.025em;margin:.85em 0 .25em;line-height:1.15}}
nav{{border-block:1px solid #bdced2;padding:12px 0}}th,td{{padding:.35em;text-align:left;border-bottom:1px solid #d3dfe2}}
table{{font-size:.9em;border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}}
section{{break-inside:avoid}}@media print{{nav{{display:none}} body{{margin:0;font-size:10pt}}}}
</style>
<body><b>{label}</b><h1>{escape(cam.title)}</h1>
<p>Tabletop toy only. Never use it for climbing or load support.</p>
<nav><a href="../index.html">Shared parts and fit test</a> · <a href="../family.html#{cam.spec.size}">3D assembly</a> · {downloads} · <a href="kit.json">Parts data</a></nav>
<p>Use the stem marked {cam.spec.size} and all four {cam.spec.accent.lower()} lobes with the nine shared V{VERSION} pieces. The trigger travels {cam.spec.travel:.2f} mm.
The keyed stem tip measures {cam.joint.length:.2f} mm. Use the same bridge and screw for every size.</p>
<p><a href="../family.html#{cam.spec.size}/fingers">Try the 18, 20 or 22 mm finger gauges</a> with the trigger open or pulled. The gauges sit 28.5 mm from the rail center. These rigid cylinders model the clearance to wires and crimps. Check comfort on the print.</p>
<h2>Print and finish</h2>
<p>Use an A1 with a 0.4 mm nozzle and textured PEI. Choose one print route.</p>
<ul><li><strong>With a shared set</strong> — Print only the five size-specific pieces. Use slot 1 for black and slot 2 for {cam.spec.accent.lower()} PETG.</li>
<li><strong>Complete kit</strong> — Use the single-bed or by-color project. Assign black, white and {cam.spec.accent.lower()} PETG to slots 1–3.</li></ul><p>
Keep the saved orientations and groups. For the single plate, keep By object. Print the lobes, trigger, white hardware, then the black stem, bridge and cover.
In the full by-color kit, only the trigger on plate 4 uses two filaments. Use the 3MF for the flush white letters.</p>
<p>Keep the 3 mm outer brim on the white axle group. Check that both shafts and all four tip supports touch the brim.
After cooling, remove the brim and the supports. Clear the split tips without cutting the hooks.</p>
<p>Print the trigger with the lettering up. Let it cool. Remove the brim and the supports under both wings.
Check both curves for sharp edges and keep the rail and wire holes clear.</p>
<p>Paint the <a href="../family.html#{cam.spec.size}/logo">WC circle</a> and <a href="../family.html#{cam.spec.size}/loop">size {cam.spec.size}</a> white.
The logo faces the trigger lettering. Hold the loop up to read the number on the nut side.</p>
<section><h2>Wire marks in millimeters</h2>
<p>Wear eye protection. Use the wire marks for your size. Measure each {wire.BLANK:g} mm blank from the lobe end. Use {wire.WIRE:g} mm wire and eight fresh #2 crimp tubes.
Keep the upper tube centered between the lobes. Check that it clears the inner face. Match the first two marks at the lobe tube. Match the last two at the trigger tube.</p>
<table><tr><th>Wire</th><th colspan="2">Lobe</th><th colspan="2">Trigger</th></tr>{marks}</table></section>
<h2>Assembly</h2>
<ol>
<li>Slide the trigger onto the rail. Fit the nut from the number side. Seat the stem in the bridge.
Use the #6-32 × 2 in screw. Insert it from the head. Keep the #1 square driver straight to protect the thin walls beside the axle bores. <a href="../family.html#{cam.spec.size}/joint">Check the joint</a>.</li>
<li>Withdraw the driver. Press the four fingers of <a href="../family.html#{cam.spec.size}/cover">black bridge cover 14</a> into the opening by hand. Stop when the rim touches the bridge. If it binds or feels loose, leave it off. To reach the screw, lift the rim with a fingernail.</li>
<li>Face the logo toward you with the head up. Point both <a href="../family.html#{cam.spec.size}/axles">axle flats</a> toward the loop. Insert A from the left into the front bore. Its grooves sit near the center. Insert B from the right into the rear bore. Its grooves sit near the ends. Seat both collars by hand. Before adding the lobes, compare all four projections from the flat bridge faces to the tips. Each is 32.25 mm nominal.</li>
<li>Loop a wire through each lobe saddle and crimp its tube.
Fit the inner lobe on B, stud toward the bridge. Loop its ring around A. Add the spacer. Fit the outer lobe on A, stud toward the cap. Loop its ring around B. Keep both wires between the lobes.
Remove both support plugs and the narrow support under the cap waist. Align the cap recess with the outer lobe boss. Press on both round ends together. Check that each hook opens behind its ledge. Repeat on the other side. <a href="../family.html#{cam.spec.size}/split">See the stack</a>.</li>
<li>Route each inner wire to the front pair of holes on its wing. Use the rear pair for each outer wire.
Hold the trigger at the upper stop. Remove slack with the lobes open before crimping.</li>
</ol>
<p>Check that all four lobes return freely without a load. Stop for binding, a raised cap or damage. Check again after 100 cycles and an overnight rest.</p>
<section><h2>Printed pieces</h2><table><tr><th>ID</th><th>Part</th><th>Set</th><th>Filament</th></tr>{parts}</table></section>
<p>Also use one #6-32 × 2 in round-head screw, one matching hex nut and four light rings (11 mm ID, 1 mm section).</p>
</body></html>"""


def build(spec, directory: Path):
    cam = MildCountry(spec)
    directory.mkdir(parents=True, exist_ok=True)
    printing.export(cam, directory)
    data = kit_data(cam)
    (directory / "kit.json").write_text(json.dumps(data, indent=2) + "\n")
    (directory / "index.html").write_text(
        guide(cam, data, printing.projects(cam, directory))
    )
    print(f"{cam.title}: {directory / 'index.html'}", flush=True)


def index(specs, destination):
    """Keep the routes disjoint. The three fit pieces can go into the final cam."""
    common = printing.common_projects(destination)
    rows = []
    gauges = []
    cams = [MildCountry(spec) for spec in specs]
    directories = {s.size: destination / folder(s) for s in specs}
    viewer.export_family(cams, directories, destination)
    for cam in cams:
        spec = cam.spec
        directory = folder(spec)
        projects = printing.projects(cam, destination / directory)
        routes = kit_data(cam)["wires"]
        values = [
            " · ".join(f"{m:.1f}" for m in routes["Left " + lane]["marks_mm"])
            for lane in ("inner", "outer")
        ]
        gauges.append(
            f"<tr><th>#{spec.size}</th><td>{spec.travel:.2f} mm</td>"
            f"<td>{values[0]}</td><td>{values[1]}</td></tr>"
        )
        rows.append(f"""<tr><th><i style="background:{cam.colors[spec.accent]}"></i>{spec.accent} #{spec.size}</th>
        <td>{spec.travel:.2f} mm</td>
        <td><a href="{directory}/{quote(projects["sized"].name)}">5 parts ↓</a></td>
        <td><a href="{directory}/index.html">Full kit &amp; guide</a></td>
        <td><a href="family.html#{spec.size}">3D view</a></td></tr>""")
    assets = Path(__file__).with_name("bench")
    page = (assets / "index.html.in").read_text().replace("{{VERSION}}", VERSION)
    # Each offline guide carries its own drawing data. Keep one source per figure.
    for name in ("trigger", "axle-fit", "end-plate", "snap-fit", "bridge-cover"):
        data = b64encode((assets / f"{name}.svg").read_bytes()).decode()
        page = page.replace("{{" + name + "}}", "data:image/svg+xml;base64," + data)
    for key, path in common.items():
        page = page.replace("{{" + key + "}}", quote(path.name))
    comparison = (
        '<a href="family.html">Compare all three in 3D ↗</a>' if len(cams) > 1 else ""
    )
    page = page.replace("{{comparison}}", comparison)
    page = page.replace("{{rows}}", "".join(rows)).replace(
        "{{kit}}", str(specs[0].size)
    )
    page = page.replace("{{gauges}}", "".join(gauges))
    if "{{" in page:
        raise ValueError("Unresolved bench guide field")
    (destination / "index.html").write_text(page)
