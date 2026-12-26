"""Build size-specific kits and bench data from one assembly instance."""

import json
from dataclasses import asdict
from html import escape
from pathlib import Path
from urllib.parse import quote

from design.components.hardware import wire
from design.products.mildcountry import printing, viewer
from design.products.mildcountry.assemblies.cam import MildCountry
from design.products.mildcountry.parts import head


def folder(spec):
    return f"{spec.size}-{spec.accent.lower()}"


def kit_data(cam):
    """Supply and placement data are computed from the same routes as the viewer."""
    parts = [
        {
            "id": n,
            "name": item.name,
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
        "travel_mm": round(cam.spec.travel, 3),
        "upper_stop_mm": cam.joint.stop,
        "lower_stop_mm": round(cam.joint.shoulder, 3),
        "pilot_mm": round(cam.joint.length, 3),
        "printed": parts,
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
        "stls": "13 STLs",
        "upgrade": "V2.2 upgrade",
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
        f"<tr><td>{p['id']:02}</td><th>{p['name']}</th><td>{', '.join(p['filaments'])}</td></tr>"
        for p in data["printed"]
    )
    label = (
        "Gold V2.3 reference geometry"
        if cam.spec.size == 2
        else "Prototype · Physical fit untested"
    )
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
<nav><a href="assembly.html">3D assembly</a> · {downloads} · <a href="kit.json">Parts data</a></nav>
<p>Use the {cam.spec.accent} stem, bridge and four lobes together. The trigger travels {cam.spec.travel:.2f} mm.
The keyed stem tip measures {cam.joint.length:.2f} mm. Keep the bridge with this size.</p>
<h2>Print and finish</h2>
<p>Use an A1 with a 0.4 mm nozzle and textured PEI. Assign black, white and {cam.spec.accent.lower()} PETG to slots 1–3.
Keep the saved orientations and groups. For the single plate, keep By object and print the black group last.
The separate plates use one color each except for the two-color trigger on plate 4.</p>
<p>Paint the <a href="assembly.html#logo">WC circle</a> and <a href="assembly.html#loop">size {cam.spec.size}</a> white.
The logo faces the trigger lettering. Hold the loop up to read the number on the nut side.</p>
<section><h2>Wire marks in millimeters</h2>
<p>Wear eye protection. Measure each {wire.BLANK:g} mm blank from the lobe end. Use {wire.WIRE:g} mm wire and eight fresh #2 crimp tubes.
Match the first two marks at the lobe tube. Match the last two at the trigger tube.</p>
<table><tr><th>Wire</th><th colspan="2">Lobe</th><th colspan="2">Trigger</th></tr>{marks}</table></section>
<h2>Assembly</h2>
<ol>
<li>Slide the trigger onto the rail. Fit the nut from the number side. Seat the stem in the bridge.
Insert the #6-32 × 2 in screw from the head. <a href="assembly.html#joint">Check the joint</a>.</li>
<li>Face the logo toward you with the head up. Insert A from the left through the front hole. Insert B from the right through the rear hole.</li>
<li>Loop a wire through each lobe saddle and crimp its tube.
Fit the inner lobe on B with its ring around A. Add the spacer. Fit the outer lobe on A with its ring around B.
Seat the cap. Check both split tips. Repeat on the other side. <a href="assembly.html#split">See the stack</a>.</li>
<li>Route each inner wire to the front pair of holes on its wing. Use the rear pair for each outer wire.
Hold the trigger at the upper stop. Remove slack with the lobes open before crimping.</li>
</ol>
<p>Check that all four lobes return freely without a load. Stop for binding, a raised cap or damage.</p>
<section><h2>Printed pieces</h2><table><tr><th>ID</th><th>Part</th><th>Filament</th></tr>{parts}</table></section>
<p>Also use one #6-32 × 2 in round-head screw, one matching hex nut and four light rings (11 mm ID, 1 mm section).</p>
</body></html>"""


def build(spec, directory: Path):
    cam = MildCountry(spec)
    directory.mkdir(parents=True, exist_ok=True)
    printing.export(cam, directory)
    viewer.export(cam, directory / "assembly.html")
    data = kit_data(cam)
    (directory / "kit.json").write_text(json.dumps(data, indent=2) + "\n")
    (directory / "index.html").write_text(
        guide(cam, data, printing.projects(cam, directory))
    )
    print(f"{cam.title}: {directory / 'index.html'}", flush=True)


def index(specs, destination):
    rows = []
    for spec in specs:
        directory = folder(spec)
        status = "V2.3 reference" if spec.size == 2 else "Prototype"
        rows.append(f"""<tr><th><i style="background:{MildCountry(spec).colors[spec.accent]}"></i>
        {spec.accent} #{spec.size}</th><td>{status}</td><td>{spec.travel:.2f} mm</td>
        <td><a href="{directory}/assembly.html">Inspect in 3D</a></td>
        <td><a href="{directory}/index.html">Print files and guide</a></td></tr>""")
    (destination / "index.html").write_text(f"""<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>MildCountry · Silver-wire family</title>
<style>
body{{font:16px/1.5 system-ui,sans-serif;color:#16343d;max-width:900px;margin:7vh auto;padding:0 16px}}
a{{color:#006860}}h1{{letter-spacing:-.04em}}th,td{{padding:14px 4px;text-align:left;border-bottom:1px solid #c6d5d8}}
i{{display:inline-block;width:12px;height:12px;border-radius:50%}}
table{{margin:30px 0;width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}}
@media(max-width:600px){{tr{{display:grid;grid-template-columns:1fr 1fr;padding:16px 0;border-bottom:1px solid #c6d5d8}}th,td{{padding:4px;border:0}}thead{{display:none}}td:nth-child(3)::before{{content:"Travel "}}}}
</style>
<h1>MildCountry · Silver-wire cams</h1>
<p>The three sizes share the trigger, both axles, two spacers and two caps. Keep each bridge with its matching stem and four lobes.</p>
<table><thead><tr><th>Size</th><th>Design</th><th>Travel</th><th>Assembly</th><th>Build</th></tr></thead><tbody>{"".join(rows)}</tbody></table>
<p>Tabletop toys only. Never use them for climbing or load support. Physical fit across sizes still needs testing.</p></html>""")
