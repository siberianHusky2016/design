"""Render the Toytem axle comparison from the two assembled CAD profiles.

Run python -m cams.Toytem.docs.v5.axle with CHROMIUM set to a Chromium executable.
Dimensions in mm, at nominal assembly clearance. Colors identify parts.
"""

import json
import os
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from design.components.hardware import screw
from design.core import viewer
from design.products.toytem.assemblies.cam import Toytem
from design.products.toytem.interfaces import FACE, GAP
from design.products.toytem.specs import RED
from design.products.toytem.viewer import _geometry

HERE = Path(__file__).resolve().parent
WIDTH, HEIGHT = 1200, 810
# The same projection and scale apply to all four sections.
AXIS, DATUM, SCALE = 140, 175, 17


def section(solid, color):
    """Cut the actual XY-centered body through the axle axis, looking along Y."""
    loops = solid.rotate((-90, 0, 0)).slice(0).to_polygons()
    path = "".join(
        "M"
        + "L".join(f"{AXIS + SCALE * x:.3f},{DATUM - SCALE * y:.3f}" for x, y in ring)
        + "Z"
        for ring in loops
    )
    return f'<path d="{path}" fill="{color}" fill-rule="evenodd"/>'


def pair(objects, sign):
    """Orient the ends with their bearing faces at Z=0 and hardware outward."""
    names = [
        "Front outer lobe" if sign > 0 else "Rear outer lobe",
        "Axle sleeve",
        "Nut cap",
        "Axle screw",
        "Axle nut",
    ]
    return [
        objects[k].rotate((0, 0 if sign > 0 else 180, 0)).translate((0, 0, -FACE))
        for k in names
    ]


def view(bodies, head, i):
    _, stem, cap, bolt, nut = bodies
    body = stem if head else cap
    hardware = bolt if head else nut
    lip = body.bounding_box()[5]
    top = hardware.bounding_box()[5]
    diff = lip - top
    label = "head" if head else "nut"
    d = DATUM - SCALE * lip
    level = DATUM - SCALE * top
    radius = body.slice(lip - 0.0001).bounds()[2]
    left, right = AXIS - SCALE * radius, AXIS + SCALE * radius
    if abs(diff) < 0.005:
        note = f"Rim flush with {label}"
    elif diff > 0:
        note = f"Rim {diff:.2f} mm above {label}"
    else:
        note = f"Metal {abs(diff):.2f} mm above rim"
    # Clip only the long shank and the continuing lobe. All visible edges
    # inside the viewport are the original axial sections.
    cross = "".join(
        section(obj, color)
        for obj, color in zip(
            bodies, ["#dbe2df", "#297d73", "#297d73", "#344854", "#64798a"], strict=True
        )
    )
    color = "#992f28" if i % 2 else "#314a48"
    return f"""<div class="cell">
    <canvas width="490" height="440"></canvas>
    <svg viewBox="0 0 334 220" role="img" aria-label="{note}. CAD height {lip:.3f} mm.">
      <defs><clipPath id="crop{i}"><rect x="12" y="38" width="251" height="166"/></clipPath></defs>
      <text text-anchor="middle" x="151" y="23" font-size="18" fill="{color}" font-weight="600">{note}</text>
      <g clip-path="url(#crop{i})">{cross}</g>
      <path d="M30 {level}H251" stroke="{color}" stroke-width="1.2" stroke-dasharray="5 4"/>
      <path d="M{left} {d - 3}V46M{right} {d - 3}V46M{left} 51H{AXIS - 37}M{right} 51H{AXIS + 37}" fill="none" stroke="#687e78" stroke-width="1"/>
      <path d="M{left} 51l7 -3v6zM{right} 51l-7 -3v6z" fill="#687e78"/>
      <text text-anchor="middle" x="{AXIS}" y="56" font-size="15.5" fill="#334f4a">Ø{2 * radius:.2f}</text>
      <path d="M{AXIS} 63V213" stroke="#829391" stroke-width=".8" stroke-dasharray="8 3 2 3"/>
      <path d="M{right} {d}H283 M249 {DATUM}H283 M276 {d}V{DATUM}" stroke="{color}" stroke-width="1.3" fill="none"/>
      <path d="M276 {d}l-4 8h8zM276 {DATUM}l-4 -8h8z" fill="{color}"/>
      <text x="305" y="{(DATUM + d) / 2 + 6}" font-size="18" fill="{color}" text-anchor="middle" font-weight="700">{lip:.3f}</text>
    </svg></div>"""


STYLE = """
*{box-sizing:border-box}
body{margin:0;color:#193331;background:#fff;font:18px/1.25 Arial,sans-serif}
main{width:1200px;border-top:6px solid #b43128}
header,footer,.note,.bands>div{display:flex;align-items:center;justify-content:space-between}
header,footer,.note{padding:0 30px}
header{height:75px}h1{font-size:32px;margin:0;letter-spacing:-1px}
.key{display:flex;gap:20px;font-size:16px;color:#384e4c}
.key span{display:flex;gap:7px;align-items:center}.key b{display:inline-block;width:13px;height:13px;border-radius:2px}
.pair,.bands{display:grid;grid-template-columns:1fr 1fr}.bands{color:white}
.bands>div{background:#1e3b38;font-weight:600;padding:0 27px;font-size:21px;height:52px}
.bands>div+div{background:#a83126}.bands span{font-size:17px}
.note{height:47px;background:#f1f4f0;border-bottom:1px solid #d2d9d5;color:#455c5a;font-size:16px}
.note strong{font-size:19px;color:#183533}
.cell{height:245px;display:flex;align-items:center;justify-content:center;gap:0;border-bottom:1px solid #ced9d5}
.cell+.cell{border-left:1px solid #ced9d5}
canvas{width:245px;height:220px}
svg{width:334px;height:220px;display:block}
footer{height:93px;line-height:1.45;background:#f7f8f6;font-size:17px}
footer b{display:block;font-size:19px}footer div+div{text-align:right}
"""
DRAW = """
const data=DATA;
const decode=x=>Uint8Array.from(atob(x),v=>v.charCodeAt(0)).buffer;
Array.from(document.querySelectorAll('canvas')).forEach((canvas,i)=>{
  const renderer=new THREE.WebGLRenderer({canvas,alpha:true,antialias:true,preserveDrawingBuffer:true});
  const m=new THREE.Group(),scene=new THREE.Scene();
  scene.add(m,new THREE.HemisphereLight(0xffffff,0xb5cbc2,1.12));
  const cam=new THREE.OrthographicCamera(-9.55,9.55,8.58,-8.58,.1,160);
  cam.position.z=80;
  for(const [x,y,z,p] of [[-18,24,15,2.1],[21,3,5,.52],[0,10,-18,1.3]]){
    const light=new THREE.DirectionalLight(0xffffff,p);
    light.position.set(x,y,z);scene.add(light);
  }
  data[i].forEach(([xyz,faces],j)=>{
    const shape=new THREE.BufferGeometry(), points=new Int16Array(decode(xyz));
    shape.setAttribute('position',new THREE.BufferAttribute(Float32Array.from(points,x=>x/100),3));
    shape.setIndex(new THREE.BufferAttribute(new (points.length<196608?Uint16Array:Uint32Array)(decode(faces)),1));
    shape.computeVertexNormals();
    const color=[0xdbe2df,0x33847b,0x33847b,0x697987,0x85939d][j];
    const mesh=new THREE.Mesh(shape,new THREE.MeshStandardMaterial({color,roughness:j<3?.66:.31,metalness:j<3?0:.30}));
    mesh.position.z=-2.5;
    m.add(mesh);
  });
  m.rotation.set(-.97,0,.39,'XYZ');
  renderer.render(scene,cam);
});
"""


def render():
    old, new = Toytem.reference(RED), Toytem(RED)
    # V4.1 and V5.1 use exactly the same axle. Keep the V5 lobes in
    # both columns so the only difference shown is the bearing assembly.
    current = {k: obj for k, _, obj, _ in new.rigid(0)}
    previous = dict(current)
    for name, _, obj, _ in old.rigid(0):
        if name in ("Axle sleeve", "Nut cap", "Axle screw", "Axle nut"):
            previous[name] = obj
    cells = [pair(obj, sign) for sign in (1, -1) for obj in (previous, current)]
    widths = [
        2 * FACE + cells[k][1].bounding_box()[5] + cells[k + 2][2].bounding_box()[5]
        for k in (0, 1)
    ]
    assert abs(widths[0] - 54.60) < 1e-5
    assert abs(widths[1] - screw.SCREW_LENGTH - screw.HEAD_HEIGHT) < 1e-5
    for i, rim, metal in ((1, 1, 3), (3, 2, 4), (3, 2, 3)):
        assert (
            abs(cells[i][rim].bounding_box()[5] - cells[i][metal].bounding_box()[5])
            < 1e-5
        )
    payload = json.dumps([[_geometry(part) for part in cell] for cell in cells])
    script = DRAW.replace("DATA", payload)
    sketches = [view(cell, k < 2, k) for k, cell in enumerate(cells)]
    html = f"""<!doctype html><meta charset="utf-8"><style>{STYLE}</style>
    <main><header><h1>Toytem Red 1.50 &nbsp;·&nbsp; Axle ends</h1>
    <div class="key"><span><b style="background:#297d73"></b>Printed rim</span><span><b style="background:#344854"></b>Screw</span><span><b style="background:#64798a"></b>Nut</span><span><b style="background:#dbe2df"></b>Lobe</span></div></header>
    <div class="bands"><div>Before &nbsp;·&nbsp; V5.1 <span>{widths[0]:.2f} mm across rims</span></div><div>After &nbsp;·&nbsp; V{new.version} <span>{widths[1]:.2f} mm across rims</span></div></div>
    <div class="note"><strong>04 &nbsp; / &nbsp; Screw end</strong><span>Round head &nbsp; {screw.HEAD_HEIGHT:.2f} mm high</span></div>
    <div class="pair">{sketches[0]}{sketches[1]}</div>
    <div class="note"><strong>05 &nbsp; / &nbsp; Nut end</strong><span>Hex nut &nbsp; {screw.NUT_H:.2f} mm high</span></div>
    <div class="pair">{sketches[2]}{sketches[3]}</div>
    <footer><div><b>Overall width reduced by {widths[0] - widths[1]:.2f} mm</b>CAD height from the bearing face &nbsp;·&nbsp; End diameter &nbsp;·&nbsp; mm</div>
    <div><b>Bearing span &nbsp; {2 * FACE:.2f} mm &nbsp;·&nbsp; Total endplay &nbsp; {8 * GAP:.2f} mm</b>Tabletop toy only. Never use for climbing.</div></footer></main>
    {viewer.three_library()}<script>{script}</script>"""
    with TemporaryDirectory() as tmp:
        source = Path(tmp) / "ends.html"
        source.write_text(html)
        subprocess.run(
            [
                os.environ["CHROMIUM"],
                "--no-sandbox",
                "--use-gl=angle",
                "--use-angle=swiftshader",
                "--enable-unsafe-swiftshader",
                "--hide-scrollbars",
                "--disable-dev-shm-usage",
                f"--window-size={WIDTH},{HEIGHT}",
                "--force-device-scale-factor=1.5",
                "--virtual-time-budget=1500",
                "--screenshot=" + str(HERE / "axle.png"),
                source.as_uri(),
            ],
            check=True,
        )


if __name__ == "__main__":
    render()
