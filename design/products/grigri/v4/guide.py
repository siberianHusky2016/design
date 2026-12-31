"""Illustrated workshop sheets. Render the actual CAD nodes in the offline viewer."""

import os
from pathlib import Path

from playwright.sync_api import sync_playwright

from . import coupon
from .model import CAM_BAND, CAM_DECK, HANDLE_BAND, HANDLE_DECK
from .stopper import CAM_ENTRY, HANDLE_ENTRY, HEIGHT

# Each row includes a short procedure and a view of the parts at that step.
# The optional focus is the center of a close-up and its height in mm.
PAGES = [
    (
        "Try the elastic first",
        "Optional test · 26 min · 3.24 g of white PETG · No supports",
        [
            (
                "Use your short screw",
                (
                    "Print <b>Elastic-test-A1.3mf</b>. Use one #6-32 × ⅜ in round or pan head screw, one plain nut and one elastic. "
                    "Use an O-ring with an <b>11 mm inside diameter and 1 mm cord</b>.<br><br>"
                    "The test uses the same posts as the handle. It does not reproduce the weight of the full grip."
                ),
                "A B C D",
                56,
                -19,
                {"A": -35, "B": -17, "C": 6, "D": 29},
                None,
                "Left to right · Sleeve A, paddles B and C, lid D",
            ),
            (
                "Align the wide opening",
                (
                    "Insert the screw through the wide end of <b>A</b>. Slide <b>B</b> onto A, post up. "
                    "Point <b>C</b> at 12 o’clock.<br><br>"
                    "Turn B <b>30° counterclockwise</b> from 6 to 5 o’clock. Lower the round opening in C over the post head. "
                    "Hold C still. Turn B back to <b>6 o’clock</b>."
                ),
                "A B C Test_screw",
                0,
                0,
                {},
                None,
                "Top view · C stays up while B turns from 6 to 5",
            ),
            (
                "Fit the loop and lid",
                (
                    "Seat the loop around the hub and <b>under both lips</b>. Hold the stack together. Tilt it with the lid off. "
                    "If the loop stays seated, fit <b>D</b> hub down, hex pocket up. Tighten the nut gently.<br><br>"
                    "Hold C and turn B counterclockwise. Release B at 40°, then near 120°. "
                    "Check the last 2 mm of return. Stop if the loop slips or binds."
                ),
                "A B C Test_elastic Test_screw",
                21,
                -49,
                {},
                [14.4, 18, 4.3, 28],
                "At rest · Both lips sit above the teal loop",
            ),
        ],
        "Use the ⅜ in screw only for this test. All three pivots in the desk model use 1 in screws.",
    ),
    (
        "Seat the white cam",
        "Parts 01, 05, 06, 07 and 11 · One #6-32 × 1 in screw, one plain nut and one elastic",
        [
            (
                "Insert the cam at 20°",
                (
                    "Place <b>01</b> posts up. Fit anchor <b>05</b> in the two round holes. Face the logo on <b>06</b> up. "
                    "At rest the heel points down and left.<br><br>"
                    "Viewed from the front, turn 06 <b>20° clockwise</b>. Pass the post head through the wide part of the slot. "
                    "Turn 06 back to rest."
                ),
                "01 05 06 07 Cam_screw",
                59,
                -11,
                {"06": 40, "07": 66, "Cam screw": 99},
                None,
                "Front at 20° · Align the post with the orange circle",
            ),
            (
                "Seat the cam loop",
                (
                    "Insert axle <b>07</b> narrow end first. Fit the screw from the front. Hold the stack together and turn it over.<br><br>"
                    "With both posts close together, ease the loop over both rims and around the hub. "
                    "Seat it <b>under both lips</b>. Keep it flat and out of the slot."
                ),
                "01 05 06 07 Cam_elastic Cam_screw",
                -138,
                24,
                {},
                [31, 56.5, 11.9, 26],
                "Rear · The loop runs outside the hub and both posts",
            ),
            (
                "Close the rear housing",
                (
                    "Check both lips before you turn the stack over again. Face the large recess in <b>11</b> toward the loop. Align the locating peg. "
                    "Lower the housing over the screw. Seat the nut in the rear pocket.<br><br>"
                    "Tighten gently from the front. Turn the cam a few degrees. Check that it returns."
                ),
                "01 05 06 07 11 Cam_elastic Cam_screw Cam_nut",
                -126,
                15,
                {"11": -44, "Cam nut": -67},
                None,
                "Rear · The PRETZL mark faces out",
            ),
        ],
        "Cut supports from 06 in sections. Protect the white post. Check the nut pocket on 11 for sag.",
    ),
    (
        "Fit the black handle",
        "Parts 02, 03 and 04 · One #6-32 × 1 in screw, one plain nut and the second elastic",
        [
            (
                "Insert the post at 30°",
                (
                    "Fit sleeve <b>03</b> and the screw from the flat back of <b>02</b>. Face the posts up. "
                    "Hold carrier <b>04</b> with its tall white peg at the upper left.<br><br>"
                    "From upright, turn the grip <b>30° counterclockwise</b> relative to 04. Lower the wide opening over the short black post. "
                    "Hold 04 still and turn the grip back upright."
                ),
                "02 03 04 Handle_screw",
                55,
                -10,
                {"03": -12, "04": 20, "Handle screw": -40},
                [14.4, 23, -2.5, 57],
                "Inside at 30° · The short post fits the round opening",
            ),
            (
                "Seat the handle loop",
                (
                    "Keep the short posts close together. Ease the loop over the rims and around the center hub. "
                    "Check that it sits flat <b>under both lips</b> before you turn the parts over.<br><br>"
                    "Keep the tall white alignment peg and the tall black drive pin outside the loop."
                ),
                "02 03 04 Handle_elastic Handle_screw",
                22,
                -44,
                {},
                [14.4, 19, 8.1, 32],
                "At rest · The short black post moves with the grip",
            ),
            (
                "Join the handle and cam",
                (
                    "Keep the handle stack posts up. Lower the chassis over it, white cam facing you. "
                    "Align the white peg with the small hole under the cam heel. Keep the black drive pin in the open cutout.<br><br>"
                    "Fit the nut in the front of <b>06</b>. Tighten the screw from the back. Check the return."
                ),
                "01 02 03 04 05 06 07 11 Cam_screw Cam_nut Handle_elastic Handle_screw Handle_nut",
                57,
                -14,
                {
                    "02": -30,
                    "03": -30,
                    "04": -30,
                    "Handle elastic": -30,
                    "Handle screw": -30,
                    "Handle nut": 14,
                },
                [14.4, 33, 5, 74],
                "Side · The round heel closes the elastic pocket",
            ),
        ],
        "If the joint rocks, lift it off. Never use screw pressure to force the alignment peg into the hole.",
    ),
    (
        "Fit the orange cover",
        "Parts 08, 09 and 12 · One #6-32 × 1 in screw and one plain nut",
        [
            (
                "Fit the upper saddle",
                (
                    "Swing the handle aside to expose the rear nut pocket. Seat the nut behind the upper pivot. "
                    "Slide the white saddle <b>12</b> over the two black posts from the front.<br><br>"
                    "Match each hole to the post of the same size. Both posts must extend above the saddle."
                ),
                "01 05 06 07 11 12 Cam_screw Cover_nut",
                49,
                -18,
                {"12": 19, "Cover nut": -14},
                [31, 86, 20, 51],
                "Upper pivot · Small stop on the left, axle on the right",
            ),
            (
                "Close the cover",
                (
                    "Place cover <b>08</b> on the large pivot with the engravings out. Guide the small stop into the curved slot underneath. "
                    "Fit retainer <b>09</b> flat side down. Insert the screw from the front.<br><br>"
                    "Tighten gently. Check for free travel. Both lower holes must line up when the cover closes."
                ),
                "all",
                53,
                -11,
                {"08": 26, "09": 40, "Cover screw": 66},
                None,
                "Front · Fit the thick retainer over the upper pivot",
            ),
            (
                "Check the returns",
                (
                    "Lay the model flat. Open the cover. Turn the cam clockwise by hand and release it. "
                    "Test the handle from a short pull and a full pull. Stop at resistance.<br><br>"
                    "Check for rub marks and loose nuts after 100 cycles. Repeat the return test after an overnight rest."
                ),
                "all",
                -13,
                -8,
                {},
                None,
                "Travel · Cam 40° · Handle 120° · Cover 135°",
            ),
        ],
        "Warning · Never insert a rope. Never use this model for climbing, belaying, rappelling or load support.",
    ),
]

# Keep the aperture and the post at the same XY location in the angled
# assembly views. The arrow joins their two screen projections.
SCENES = {
    (1, 2): {
        "test": HANDLE_ENTRY,
        "entry": [*coupon.BAND.moving(HANDLE_ENTRY), coupon.DECK + HEIGHT],
    },
    (1, 3): {"lips": "test"},
    (2, 1): {
        "cam": CAM_ENTRY,
        "arrow": [*CAM_BAND.moving(CAM_ENTRY), CAM_DECK - HEIGHT + 40, 15.6],
    },
    (2, 2): {"lips": "cam"},
    (3, 1): {
        "handle": HANDLE_ENTRY,
        "arrow": [
            *HANDLE_BAND.moving(HANDLE_ENTRY),
            HANDLE_DECK + HEIGHT,
            HANDLE_DECK + 20,
        ],
    },
    (3, 2): {"lips": "handle"},
    (4, 3): {"cam": 14, "handle": 74, "cover": 110},
}

RENDER = """([ids,yaw,pitch,offsets,focus,config])=>{
  const names=ids.split(' ').map(n=>n.replaceAll('_',' '));
  const fixture=names.includes('A');
  Object.assign(state,{view:fixture?'test':'assembled',lid:false,cam:0,handle:0,test:0,cover:0,spread:0},config);
  pose();
  for(const {obj,key,group} of allParts){
    const id=fixture?key.trim():key;
    obj.visible=isTest(group)===fixture&&(ids==='all'||names.includes(obj.name)||names.includes(id));
    obj.position.z=offsets[obj.name]??offsets[id]??0;
  }
  world.rotation.set(pitch*rad,yaw*rad,0,'XYZ');
  world.updateMatrixWorld(true);
  const bounds=new T.Box3();
  for (const {obj} of allParts) if(obj.visible) bounds.expandByObject(obj);
  const center=focus?new T.Vector3(...focus.slice(0,3)).applyMatrix4(world.matrixWorld):bounds.getCenter(new T.Vector3());
  const size=bounds.getSize(new T.Vector3()), w=1120,h=820;
  const mm=focus?focus[3]/h:Math.max(size.x/w,size.y/h)*1.12;
  renderer.setPixelRatio(1);renderer.setSize(w,h,false);
  Object.assign(camera,{left:center.x-w*mm/2,right:center.x+w*mm/2,bottom:center.y-h*mm/2,top:center.y+h*mm/2});
  camera.updateProjectionMatrix();camera.updateMatrixWorld();
  sun.position.copy(center).add(new T.Vector3(-200,245,430));sun.target.position.copy(center);
  Object.assign(sun.shadow.camera,{left:-100,right:100,top:100,bottom:-100,near:150,far:900});
  sun.shadow.camera.updateProjectionMatrix();
  if(depth){
    depth.setSize(w,h);depthScale.value.set(1/w,1/h,mm,2.6);
    renderer.setRenderTarget(depth);scene.overrideMaterial=depthMaterial;renderer.shadowMap.enabled=false;
    renderer.render(scene,camera);renderer.shadowMap.enabled=true;scene.overrideMaterial=null;renderer.setRenderTarget(null);
  }
  renderer.render(scene,camera);
  if(!config.entry&&!config.arrow&&!config.lips)return canvas.toDataURL('image/png');
  const sheet=document.createElement('canvas');sheet.width=w;sheet.height=h;
  const context=sheet.getContext('2d');
  context.drawImage(canvas,0,0);
  const project=(x,y,z)=>{
    const p=new T.Vector3(x,y,z).applyMatrix4(world.matrixWorld).project(camera);
    return [(1+p.x)*w/2,(1-p.y)*h/2];
  };
  const color='#e8631a';
  context.lineCap='round';context.lineJoin='round';
  function line(path,width,stroke){
    context.beginPath();path.forEach(p=>context.lineTo(...p));
    context.lineWidth=width+8;context.strokeStyle='#fff';context.stroke();
    context.lineWidth=width;context.strokeStyle=stroke;context.stroke();
  }
  function marker(point,r){
    context.beginPath();context.arc(...point,r,0,Math.PI*2);
    context.strokeStyle='#fff';context.lineWidth=17;context.stroke();
    context.strokeStyle=color;context.lineWidth=9;context.stroke();
  }
  function arrow(start,end){
    const theta=Math.atan2(end[1]-start[1],end[0]-start[0]);
    const wing=a=>[end[0]-37*Math.cos(theta+a),end[1]-37*Math.sin(theta+a)];
    line([start,end],10,color);line([wing(.52),end,wing(-.52)],10,color);
  }
  function label(text,x,y,ink){
    context.font='bold 40px Arial';context.textBaseline='middle';context.textAlign='center';
    const half=context.measureText(text).width/2+20;
    if(x-half<6||x+half>w-6||y<37||y>h-37)throw Error("Label outside illustration: "+text);
    context.fillStyle=ink;context.beginPath();context.roundRect(x-half,y-31,2*half,62,13);
    context.fill();context.fillStyle='white';context.fillText(text,x,y+2);
  }
  if(config.entry){
    const [x,y,z]=data.test.origin;
    const a=project(x,y-25,z),b=project(x+12.5,y-25*Math.cos(Math.PI/6),z);
    marker(project(...config.entry),3.55/mm);
    arrow(a,b);
    label('30°',a[0]+55,a[1]-69,'#a44111');
    label('C',...project(x,y+24,z),'#006c60');
    label('B',b[0]+74,b[1],'#006c60');
  }
  if(config.arrow){
    const [x,y,z0,z1]=config.arrow;
    const start=project(x,y,z0),end=project(x,y,z1);
    const length=Math.hypot(end[0]-start[0],end[1]-start[1]);
    const along=d=>start.map((v,i)=>v+(end[i]-v)*d/length);
    marker(end,3.5/mm);arrow(along(3/mm),along(length-4/mm));
  }
  if(config.lips){
    const spec=data[config.lips],rear=config.lips==='cam';
    for(const key of ['fixed','moving']){
      const point=project(...spec[key]);
      const x=rear||key==='fixed'?145:w-145;
      const y=rear&&key==='fixed'?105:h-112;
      line([[x,y],point],6,'#007666');
      context.fillStyle='white';context.beginPath();context.arc(...point,14,0,Math.PI*2);context.fill();
      context.fillStyle='#007666';context.beginPath();context.arc(...point,9,0,Math.PI*2);context.fill();
      label(key==='fixed'?'Fixed lip':'Moving lip',x,y,'#006c60');
    }
  }
  return sheet.toDataURL('image/png');
}"""

STYLE = """
@page {size:letter;margin:0}
*{box-sizing:border-box} body{margin:0;font:15px/1.38 Arial,sans-serif;color:#232926}
article{width:8.5in;height:11in;break-after:page;padding:37px 44px 28px;display:flex;flex-direction:column}
article:last-child{break-after:auto} header,footer{display:flex;justify-content:space-between;align-items:center}
header{font:700 12px monospace;letter-spacing:1px;color:#14665c}
header b{color:#b64613} h1{margin:14px 0 2px;font-size:36px;letter-spacing:-1.5px;line-height:1.1}
p{margin:0 0 17px;color:#515957;font-size:14px}
section{display:grid;grid-template-columns:314px 1fr;align-items:center;border-top:1px solid #cbcfc6;gap:24px;height:273px}
figure{margin:0} img{display:block;width:100%;height:222px;object-fit:contain;background:#f4f3ed;border-radius:9px}
figcaption{font-size:11px;color:#45524b;text-align:center;margin-top:6px;line-height:1.15}
h2{font-size:20px;line-height:1.17;letter-spacing:-.45px;margin:0 0 11px}
h2 b{color:#b64613;margin-right:9px;font:700 16px monospace}
footer{margin-top:auto;border-top:2px solid #1b3630;font-size:12px;font-weight:600;padding-top:10px;color:#224e47}
"""


def write(directory: Path):
    with sync_playwright() as api:
        browser = api.chromium.launch(
            executable_path=os.environ.get("CHROMIUM_BIN")
            or os.environ.get("CHROMIUM"),
            args=["--enable-unsafe-swiftshader", "--use-angle=swiftshader"],
        )
        page = browser.new_page(offline=True)
        page.goto((directory / "Desk.html").resolve().as_uri())
        page.wait_for_function("typeof state!=='undefined' && state.view==='assembled'")
        body = f"<title>PRETZL GRIGRI V4.1 · Bench guide</title><style>{STYLE}</style>"
        for i, (title, caption, rows, foot) in enumerate(PAGES, 1):
            body += f"""<article><header><span><b>PRETZL / V4.1</b> &nbsp; GRIGRI DESK MODEL</span>
                <span>DISPLAY ONLY &nbsp; · &nbsp; {i:02} / 04</span></header>
                <h1>{title}</h1><p>{caption}</p>"""
            for n, (label, text, ids, yaw, pitch, offsets, focus, note) in enumerate(
                rows, 1
            ):
                image = page.evaluate(
                    RENDER, [ids, yaw, pitch, offsets, focus, SCENES.get((i, n), {})]
                )
                body += f"""<section><figure><img src="{image}"><figcaption>{note}</figcaption></figure>
                    <div><h2><b>{n:02}</b>{label}</h2>{text}</div></section>"""
            body += f"<footer>{foot}</footer></article>"
        paper = browser.new_page(offline=True)
        paper.set_content(body)
        assert paper.evaluate(
            "Array.from(document.images).every(i=>i.complete && i.naturalWidth>0)"
        )
        assert paper.evaluate(
            """Array.from(document.querySelectorAll('section')).every(row=>
              Array.from(row.children).every(cell=>cell.scrollHeight < row.clientHeight-4))
              && Array.from(document.querySelectorAll('article')).every(page=>
                page.scrollHeight<=page.clientHeight && page.lastElementChild.getBoundingClientRect().bottom
                  <= page.getBoundingClientRect().bottom-24)"""
        )
        paper.pdf(
            path=directory / "Bench.pdf",
            prefer_css_page_size=True,
            print_background=True,
        )
        browser.close()
