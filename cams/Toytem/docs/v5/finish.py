"""Render both sides of the V5 trigger from the same solids as the print projects.

Use the CAD Python environment and set CHROMIUM to a local Chromium executable.
"""

import json
import os
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from design.core import viewer
from design.products.toytem.parts import keyed_trigger as grip
from design.products.toytem.viewer import _geometry

HERE = Path(__file__).resolve().parent
SHEET = """<!doctype html><meta charset="utf-8"><style>
*{box-sizing:border-box}body{margin:0;color:#163032;font:18px/1.3 Arial,sans-serif}
main{width:1140px; background:#fafbf8}
header,footer{display:flex;align-items:center;justify-content:space-between;padding:0 34px}
header{height:80px;border-top:5px solid #b93026;font-weight:700;letter-spacing:-.85px;font-size:29px}
header span{font:600 16px monospace;color:#9e342b;letter-spacing:1.4px}
.row{display:grid;grid-template-columns:1fr 1fr;color:white;background:#203938}
.row b{padding:12px 30px;font-size:20px}.row b+b{background:#a52d22}
section{padding:15px 0 0;background:#eff2ef;text-align:center;color:#435858;letter-spacing:1.8px;font:600 16px monospace;border-bottom:1px solid #d0d7d1}
canvas{display:block;width:1140px;height:202px}footer{height:62px;font-size:17px}
</style><main><header>Toytem &nbsp;·&nbsp; Trigger finish<span>RED 1.50</span></header>
<div class="row"><b>V5.0 &nbsp; / &nbsp; Logo on cap</b><b>V5.1 &nbsp; / &nbsp; Logo on main body</b></div>
<section>SCREW SIDE &nbsp; · &nbsp; REMOVABLE COVER<canvas></canvas></section>
<section>REAR &nbsp; · &nbsp; CONTINUOUS FACE<canvas></canvas></section>
<footer><b>White inlay &nbsp;·&nbsp; 0.60 mm deep</b><span>Full Red kit uses a red cap. Trigger-only kit uses black.</span></footer></main>
<!-- THREE --><script>
const shapes=DATA.map(([xyz,idx])=>{
  const unpack=s=>Uint8Array.from(atob(s),c=>c.charCodeAt(0)).buffer;
  const g=new THREE.BufferGeometry(), pts=new Int16Array(unpack(xyz));
  g.setAttribute('position',new THREE.BufferAttribute(Float32Array.from(pts,x=>x/100),3));
  g.setIndex(new THREE.BufferAttribute(new (pts.length<3*65536?Uint16Array:Uint32Array)(unpack(idx)),1));
  g.computeVertexNormals();return g;
});
for (const [i,canvas] of Array.from(document.querySelectorAll('canvas')).entries()){
  const r=new THREE.WebGLRenderer({canvas,alpha:true,antialias:true,preserveDrawingBuffer:true});
  r.setSize(2280,404,false);
  const camera=new THREE.OrthographicCamera(-39,39,13.82,-13.82,1,1000);
  camera.position.z=250;
  for(const col of [0,1]){
    const scene=new THREE.Scene(),group=new THREE.Group();
    scene.add(group,new THREE.HemisphereLight(0xffffff,0xd9e5e3,1.12));
    for(const v of [[-28,70,50,1.85],[60,2,32,.63],[4,8,-80,.9]]){
      const light=new THREE.DirectionalLight(0xffffff,v[3]);light.position.set(...v.slice(0,3));scene.add(light);
    }
    for (const j of (col?[0,4,5,6]:[0,1,2,3])){
      const color=j===3||j===6?0xf8f9f7:j===5?0xc72821:0x34383c;
      const mesh=new THREE.Mesh(shapes[j],new THREE.MeshStandardMaterial({color,roughness:.68}));
      mesh.position.y=85.85;group.add(mesh);
    }
    group.rotation.set(.21,(i?1:-1)*Math.PI/2+.19,0);
    r.setScissorTest(true);r.setScissor(1140*col,0,1140,404);r.setViewport(1140*col,0,1140,404);
    r.render(scene,camera);
  }
}
</script>"""


def render():
    back = grip.wing(False)
    ink = grip.rear_inlay()
    shapes = [
        grip.wing(True),
        back,
        grip.cover_base(),
        grip.logo_inlay(),
        back - ink,
        grip.plain_cover(),
        ink,
    ]
    html = SHEET.replace("DATA", json.dumps([_geometry(s) for s in shapes]))
    with TemporaryDirectory() as tmp:
        source = Path(tmp) / "finish.html"
        source.write_text(html.replace("<!-- THREE -->", viewer.three_library()))
        subprocess.run(
            [
                os.environ["CHROMIUM"],
                "--no-sandbox",
                "--enable-unsafe-swiftshader",
                "--use-gl=angle",
                "--use-angle=swiftshader",
                "--hide-scrollbars",
                "--disable-dev-shm-usage",
                "--window-size=1140,668",
                "--force-device-scale-factor=1.5",
                "--virtual-time-budget=1500",
                "--screenshot=" + str(HERE / "rear-logo.png"),
                source.as_uri(),
            ],
            check=True,
        )


if __name__ == "__main__":
    render()
