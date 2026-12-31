"""Close-ups of the three open mechanisms and a section through the new pin."""

import os
from pathlib import Path

import numpy as np
from playwright.sync_api import sync_playwright

from . import coupon
from .band import POST
from .model import CAM_BAND, HANDLE_BAND
from .stopper import HEAD, HEIGHT, LIP, NECK

# Level the pair of heads and look under the lip from outside the loop.
# Render from the actual assemblies in the offline viewer. The ring is
# deliberately shown without the keeper, as during installation.
SHOT = """([view,focus,roll,tilt,width])=>{
  Object.assign(state, {view,cam:0,handle:0,cover:0,test:0,lid:false,spread:0});
  pose();
  world.rotation.set(0,0,0);
  if(view==="cam")world.rotateY(Math.PI);
  world.rotateOnWorldAxis(new T.Vector3(0,0,1),roll);
  world.rotateOnWorldAxis(new T.Vector3(1,0,0),-tilt*rad);
  world.updateMatrixWorld(true);
  const center=new T.Vector3(...focus).applyMatrix4(world.matrixWorld);
  const w=1152,h=848, mm=width/w;
  renderer.setPixelRatio(1);renderer.setSize(w,h,false);
  Object.assign(camera,{left:center.x-w*mm/2,right:center.x+w*mm/2,
      bottom:center.y-h*mm/2,top:center.y+h*mm/2});
  camera.updateProjectionMatrix();camera.updateMatrixWorld();
  sun.position.copy(center).add(new T.Vector3(-200,245,430));sun.target.position.copy(center);
  Object.assign(sun.shadow.camera,{left:-26,right:26,top:26,bottom:-26,near:150,far:900});
  sun.shadow.camera.updateProjectionMatrix();
  if(depth){
    depth.setSize(w,h);depthScale.value.set(1/w,1/h,mm,2.6);
    renderer.setRenderTarget(depth);scene.overrideMaterial=depthMaterial;renderer.shadowMap.enabled=false;
    renderer.render(scene,camera);renderer.shadowMap.enabled=true;scene.overrideMaterial=null;renderer.setRenderTarget(null);
  }
  renderer.render(scene,camera);
  return canvas.toDataURL('image/png');
}"""


def closeup(page, name, band):
    avg = (band.fixed + band.moving(0)) / 2
    delta = avg - band.center
    roll = -np.pi / 2 - np.arctan2(delta[1], band.sign * delta[0])
    center = [*(avg - 0.25 * delta), band.z + band.sign * 0.55]
    return page.evaluate(SHOT, [name, center, roll, 55, 18.8])


def section():
    # Section along the radius of the stationary peg. At this cut only
    # the outside strand crosses the section. Plot actual stretched cord.
    r, _ = HANDLE_BAND.section(0)
    x, y, s = 294, 269, 68
    left, right = x - HEAD * s, x + HEAD * s
    neck = x + POST * s
    tip = y - HEIGHT * s
    lip = y - NECK * s
    rx, ry = neck + r * s, y - 0.7 * s
    profile = [
        (POST, 0),
        (POST, NECK),
        (POST + 0.20, NECK),
        (HEAD, NECK + 0.4),
        (HEAD, HEIGHT - 0.12),
        (HEAD - 0.12, HEIGHT),
    ]
    outline = profile + [(-a, b) for a, b in reversed(profile)]
    points = " ".join(f"{x + a * s:.2f},{y - b * s:.2f}" for a, b in outline)
    return f"""<svg viewBox="0 0 765 328">
    <g stroke="#617069" stroke-width="1.6" fill="none">
      <path d="M{left} {tip - 4}V52 M{right} {tip - 4}V52 M{left} 67H{right}"/>
      <path d="M{left + 11} 62L{left} 67L{left + 11} 72 M{right - 11} 62L{right} 67L{right - 11} 72"/>
    </g>
    <text x="{x}" y="47" text-anchor="middle">Ø {2 * HEAD:.1f} mm head</text>
    <path d="M42 269H560V295H42Z" fill="#bbc5c1"/>
    <polygon points="{points}" fill="#e3e7e4" stroke="#42504c" stroke-width="2"/>
    <path d="M{x} {tip - 12}V292" stroke="#99a49e" stroke-dasharray="9 5"/>
    <path d="M{neck} {lip}h{0.2 * s}l{0.4 * s} {-0.4 * s}v{-0.28 * s}" stroke="#da5d27" stroke-width="6" fill="none" stroke-linejoin="round"/>
    <rect x="174" y="179" width="240" height="64" fill="#e3e7e4"/>
    <text x="{x}" y="219" text-anchor="middle">Ø {2 * POST:.1f} mm stem</text>
    <circle cx="{rx}" cy="{ry}" r="{r * s}" fill="#008b79" stroke="#005e57" stroke-width="2"/>
    <path d="M{right - 4} {tip + 26}L537 100H566" fill="none" stroke="#b74e22" stroke-width="2.5"/>
    <text x="581" y="108" fill="#b74e22">{LIP:.1f} mm lip</text>
    <path d="M{rx} {ry}H564" fill="none" stroke="#006f62" stroke-width="2.5"/>
    <text x="581" y="{ry + 8}" fill="#006f62">Elastic</text>
    </svg>"""


def write(directory: Path):
    with sync_playwright() as api:
        browser = api.chromium.launch(
            executable_path=os.environ.get("CHROMIUM_BIN")
            or os.environ.get("CHROMIUM"),
            args=["--enable-unsafe-swiftshader", "--use-angle=swiftshader"],
        )
        page = browser.new_page(offline=True, viewport={"width": 1500, "height": 1040})
        page.goto((directory / "Desk.html").resolve().as_uri())
        page.wait_for_function("typeof state!=='undefined' && state.view==='assembled'")
        figures = ""
        for name, title, band in (
            ("cam", "Cam", CAM_BAND),
            ("handle", "Handle", HANDLE_BAND),
            ("test", "Elastic test", coupon.BAND),
        ):
            src = closeup(page, name, band)
            figures += (
                f'<figure><img src="{src}"><figcaption>{title}</figcaption></figure>'
            )
        doc = browser.new_page(offline=True, viewport={"width": 1500, "height": 1040})
        doc.set_content(f"""<!doctype html><style>
          *{{box-sizing:border-box}}body{{margin:0;background:#faf9f5;color:#1e2b29;font:26px Arial,sans-serif}}
          main{{padding:46px 54px 28px}}header{{display:flex;align-items:center;justify-content:space-between;margin-bottom:32px}}
          h1{{font-size:55px;line-height:1.1;letter-spacing:-2.4px;margin:0}}
          header span{{color:#b94b1e;font:600 23px monospace;letter-spacing:.5px}}
          .samples{{display:flex;gap:21px}}figure{{margin:0;flex:1}}
          img{{width:100%;display:block;border-radius:15px;background:#e7e6df}}
          figcaption{{font-weight:600;text-align:center;margin-top:16px;font-size:29px;letter-spacing:-.5px}}
          .lower{{margin-top:30px;border-top:2px solid #d9ddd9;display:flex;align-items:center;padding-top:17px;gap:43px}}
          svg{{width:763px;flex-shrink:0;display:block;font:600 25px Arial;fill:#354340}}
          h2{{font-size:36px;letter-spacing:-1px;margin:0 0 13px}}
          p{{line-height:1.36;font-size:27px;margin:0;color:#3f4f4b}}
          .key{{color:#006f62;font:600 20px monospace;letter-spacing:1.7px;margin-bottom:12px}}
          footer{{border-top:2px solid #d9ddd9;padding-top:19px;display:flex;justify-content:space-between;font-size:21px;color:#53605c}}
        </style><main><header><h1>How the elastic stays on</h1><span>PRETZL &nbsp; / &nbsp; V4.1</span></header>
        <div class="samples">{figures}</div>
        <div class="lower">{section()}<div><div class="key">SIDE SECTION</div>
        <h2>One lip on each post</h2>
        <p>Slide the moving post back to the rest position. Ease the loop over both heads. Check that it sits below both lips before you fit the cover.</p>
        </div></div><footer><span>CAD close-ups at rest · Covers removed</span><span>11 mm inside diameter · 1 mm cord</span></footer></main>""")
        assert doc.evaluate("Array.from(document.images).every(i=>i.naturalWidth>0)")
        doc.locator("main").screenshot(path=directory / "Stoppers.png")
        browser.close()
