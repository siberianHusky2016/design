"""Offline inspection sheet for the Toytem Red model."""

import base64
import json
from pathlib import Path

import numpy as np

from shared.cams import model

from . import snap


def _section():
    """Cut the real joint through the clip. Keep the complete clip visible."""
    rail, loop, _ = snap.joint()
    for name, mat, obj in [
        ("One-piece stem", "body", rail.trim_by_plane((0, -1, 0), 101)),
        ("Thumb saddle", "white", loop.trim_by_plane((0, 1, 0), -131.2)),
    ]:
        for piece in obj.trim_by_plane((0, 0, -1), -snap.Z).decompose():
            yield name, mat, model.mesh_of(piece), (0, 0, 0)
    # The squeezed model has vertices along the bend. The viewer recovers
    # their relaxed positions from the same nominal deflection curve.
    yield "Snap clip", "red", model.mesh_of(snap.clip(snap.PRESS)), (35, 0, 0)


def save(items, output):
    src = (Path(model.__file__).parent / "docs/assembly.html").read_text()
    start = src.index("<!--\nThe MIT License")
    three = src[start : src.index("</script>", start) + 9]
    data = []

    def b64(buf):
        return base64.b64encode(buf.tobytes()).decode("ascii")

    items = list(items)
    section_start = len(items)
    for label, material, mesh, displacement in [*items, *_section()]:
        v = np.asarray(mesh.vertices)
        lower = v.min(axis=0)
        size = np.maximum(1e-8, v.max(axis=0) - lower)
        pos = np.rint((v - lower) / size * 65535).astype("<u2")
        typ = "<u2" if len(pos) < 65536 else "<u4"
        faces = np.asarray(mesh.faces, dtype=typ)
        data.append(
            [
                label,
                material,
                list(map(float, displacement)),
                lower.tolist(),
                size.tolist(),
                b64(pos),
                b64(faces),
            ]
        )
    payload = json.dumps(data, separators=(",", ":"), ensure_ascii=True).replace(
        "<", r"\u003c"
    )
    output.write_text(
        TEMPLATE.replace("/*THREE*/", three)
        .replace("/*MESHES*/", payload)
        .replace("/*SECTION*/", str(section_start))
        .replace(
            "/*FORK*/",
            json.dumps(
                [
                    snap.ROOT,
                    snap.CATCH,
                    snap.Y,
                    snap.PRESS,
                    snap.FREE_AT,
                    snap.SQUEEZED_AT,
                ]
            ),
        ),
        encoding="utf-8",
    )


TEMPLATE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>Toytem #2 Red · Black oxide</title>
<style>
:root{color-scheme:light;--red:#bc2430;--muted:#62707b;--edge:#d8dfe2;--dark:#1c2730}
*{box-sizing:border-box}
html,body{margin:0;height:100%;color:var(--dark);font:15px/1.42 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;overscroll-behavior:none}
body{display:grid;grid-template-columns:clamp(270px,24vw,325px) 1fr;height:100dvh}
h1,p{margin:0}
h1{font-size:clamp(24px,2.1vw,31px);line-height:1.13;letter-spacing:-1.1px;font-weight:720}
h1 b{color:var(--red);font-weight:inherit}
aside{background:white;border-right:1px solid var(--edge);display:flex;flex-direction:column;padding:clamp(20px,4vh,42px) clamp(19px,2vw,32px) 23px;gap:clamp(13px,3.5vh,42px);overflow:auto}
.micro{font-size:11px;letter-spacing:.115em;font-weight:650;text-transform:uppercase;color:var(--muted)}
header .micro{color:var(--red);display:flex;align-items:center;gap:9px;margin:0 0 13px}
header .micro:before{content:"";background:currentColor;width:19px;height:3px}
header p{font-size:13px;color:var(--muted);margin-top:9px}
nav{display:grid;gap:4px;margin:12px -9px 0}
button{font:inherit;background:none;border:0;color:inherit;padding:0;cursor:pointer;touch-action:manipulation}
button:focus-visible,input:focus-visible,canvas:focus-visible,select:focus-visible{outline:3px solid #30789e;outline-offset:2px}
button:hover{background:#f2f4f6}
nav button{font-size:15px;font-weight:560;text-align:left;display:flex;align-items:center;gap:12px;padding:13px 12px;border-radius:9px}
nav button[aria-pressed=true]{background:#fcecef;color:#a51e2b}
nav button[aria-pressed=true]:after{content:"";width:6px;height:6px;background:currentColor;border-radius:50%;margin-left:auto}
svg{display:block;width:22px;height:22px;stroke:currentColor;stroke-width:1.6;stroke-linecap:round;stroke-linejoin:round;fill:none;flex-shrink:0}
label{display:flex;justify-content:space-between;align-items:center;font-weight:650}
output{font-size:13px;color:var(--red);font-variant-numeric:tabular-nums}
input{width:100%;margin:8px 0 1px;accent-color:var(--red);cursor:pointer;height:20px}
.ends{display:flex;justify-content:space-between;color:var(--muted);font-size:12px}
.ends button{padding:4px 0}
aside footer{margin-top:auto;border-top:1px solid var(--edge);padding-top:17px;color:var(--muted);font-size:13px;line-height:1.55}
aside footer b{display:block;font-weight:650;color:var(--dark);margin-bottom:2px}
main{position:relative;display:grid;grid-template-rows:min-content 1fr min-content;min-width:0;min-height:0;overflow:hidden;background:radial-gradient(ellipse at center,#fff5 10%,#ebeff200 75%),radial-gradient(#b1c1c95c .8px,transparent .9px) center/25px 25px,#e9eff2}
#viewport{position:relative;min-height:0;min-width:0}
canvas{position:absolute;inset:0;width:100%;height:100%;touch-action:none;cursor:grab;display:block}
canvas:active{cursor:grabbing}
.toolbar,.hint{display:flex;align-items:center;justify-content:space-between;gap:14px;padding:17px 21px 4px}
.hint{padding:7px 21px 17px;min-height:52px;color:#52616b;font-size:12px}
.tools{display:flex;align-items:center;background:#fffffff7;border-radius:9px;border:1px solid #d7dee2;overflow:hidden;box-shadow:0 2px 5px #132a3606}
.tools button{width:38px;height:35px;display:grid;place-items:center}
.tools button+button{border-left:1px solid #e3e7ea}
.tools svg{width:17px;height:17px;stroke-width:1.9}
.tools button.caption{width:auto;padding:0 13px;font-size:13px;font-weight:550}
.finish{display:flex;align-items:center;gap:9px;font-size:13px;color:var(--muted);font-weight:550}
#finish{font:inherit;cursor:pointer;color:var(--dark);padding:0 6px;background:#fff;border:1px solid #d7dee2;border-radius:9px;height:37px}
@media(max-width:960px){.finish span{display:none}}
#pick{font-size:13px;color:var(--dark);font-weight:600;margin-left:auto;text-align:right;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
#notice{position:absolute;inset:20%;text-align:center;font-size:16px;margin:auto;height:fit-content}
#mini{display:none}
@media (max-width:730px){
 body{display:flex;flex-direction:column}
 aside{display:contents}
 header{order:0;padding:14px 16px 7px;display:grid;grid-template-columns:1fr auto;align-items:baseline;column-gap:6px}
 h1{font-size:22px;grid-row:1;letter-spacing:-.6px}
 header .micro{grid-column:2;grid-row:1;margin:0;font-size:10px}
 header .micro:before,.views .micro,aside footer,.ends,.hint .desktop{display:none}
 header p{font-size:12px;margin-top:2px;grid-column:1/-1}
 .views{order:1;padding:3px 10px 9px}
 nav{margin:0;grid-template-columns:repeat(5,1fr);gap:3px}
 nav button{padding:10px 5px;font-size:13px;justify-content:center}
 nav button svg,nav button[aria-pressed=true]:after,nav button .desktop{display:none}
 main{order:2;flex:1;border-block:1px solid var(--edge)}
 .toolbar{padding:9px 10px 3px;gap:4px}
 #finish{font-size:12px;height:33px;padding:0 3px}
 .tools button{width:33px;height:31px}
 .tools button.caption{font-size:12px;padding:0 10px}
 .hint{padding:5px 12px 9px;min-height:34px}
 #mini{display:block;white-space:nowrap}
 .spread{order:3;display:flex;align-items:center;gap:14px;padding:13px 18px calc(13px + env(safe-area-inset-bottom))}
 label{font-size:14px;gap:9px}
 output{width:34px}
 input{min-width:0;margin:2px 0}
}
@media(max-width:360px){
 .toolbar{padding-inline:5px}
 .tools button.caption{padding:0 5px}
 .tools button{width:29px}
}
@media (max-height:480px) and (orientation:landscape){
 body{display:grid;grid-template-columns:215px 1fr}
 aside{display:flex;padding:12px 16px;gap:10px}
 header{display:block;padding:0}
 h1{font-size:20px}
 header p{font-size:12px;margin-top:3px}
 header p:before{content:"Concept · ";color:var(--red);font-weight:600}
 header .micro,.views .micro,aside footer,nav svg,.ends,.hint span,#mini{display:none}
 .hint{pointer-events:none;position:absolute;bottom:0;right:0;min-height:0;padding:5px 9px}
 #pick:not(:empty){background:#fffe;padding:4px 8px;border-radius:5px}
 nav button .desktop{display:inline}
 .views,.spread{padding:0}
 .spread{display:block}
 nav{margin:0;display:grid;grid-template-columns:1fr;gap:1px}
 nav button{justify-content:start;padding:6px 8px;font-size:13px}
 .toolbar{padding:7px 7px 0;gap:4px}
 .tools button.caption{padding:0 9px}
 .tools button{height:28px;width:31px}
 #finish{height:30px;font-size:12px;padding:0 3px}
}
#motion label{font-size:14px}
#motion output{font-size:12px}
#motion input{margin:4px 0 7px}
#motion .micro{margin-bottom:11px;display:block}
@media(max-width:730px) and (orientation:portrait),(max-width:730px) and (min-height:481px){
 #motion{order:3;display:grid;grid-template-columns:1fr 1fr;gap:0 22px;padding:12px 18px 0}
 #motion .micro{display:none}
 #motion input{margin-bottom:0}
 #motion label{gap:4px}
 #motion output{width:auto}
 .spread{padding-top:8px}
}
@media(min-width:731px) and (max-height:760px){
 aside{gap:17px;padding-block:20px}
 nav{margin-top:5px}
 nav button{padding-block:8px}
 aside footer{padding-top:10px}
}
@media(max-height:480px) and (orientation:landscape){
 #motion .micro{display:none}
 #motion>div{display:grid;grid-template-columns:96px 1fr;gap:4px;align-items:center}
 #motion input{margin:2px 0}
 #motion label{gap:0;font-size:12px}
 #motion output{width:auto;font-size:11px;margin-right:4px}
 .spread{display:grid;grid-template-columns:96px 1fr;gap:4px}
 .spread label,.spread output{font-size:12px}
 aside{gap:7px;padding-block:9px}
 nav button{padding-block:4px}
}
body.cut #motion,body.cut .finish{display:none}
#cutNote{display:none;font-size:14px;line-height:1.5;color:#53616a}
#cutNote b{color:var(--red)}
body.cut #cutNote{display:block}
body.cut .spread label{gap:8px}
@media(max-width:730px){body.cut .spread output{width:auto}}
@media(max-width:730px) and (orientation:portrait),(max-width:730px) and (min-height:481px){
 #cutNote{order:3;padding:10px 18px 2px;font-size:13px}
}
@media(max-height:480px) and (orientation:landscape){#cutNote{font-size:12px}}
</style></head>
<body>
<aside>
<header><div class="micro">Black oxide</div><h1>Toytem <b>#2 Red</b></h1><p>Tabletop only · Never use for climbing</p></header>
<section class="views"><div class="micro">Inspect</div><nav aria-label="Assembly views">
<button data-view="0" aria-pressed="true" title="Full assembly (1)"><svg viewBox="0 0 24 24"><path d="M3 8V3h5M16 3h5v5M21 16v5h-5M8 21H3v-5M9 8l3-2 3 2v8l-3 2-3-2z"/></svg><span>Full<span class="desktop"> assembly</span></span></button>
<button data-view="1" aria-pressed="false" title="Head (2)"><svg viewBox="0 0 24 24"><path d="M3 9c-2 8 8 14 17 8 4-3-2-9-5-12-2-2-5-1-7 0L3 9Z"/><circle cx="11" cy="9" r="2.7"/><path d="m6 12 3 3h5l2-2"/></svg>Head</button>
<button data-view="2" aria-pressed="false" title="Trigger (3)"><svg viewBox="0 0 24 24"><path d="M9 3v6H2l1 4 6 1 1 7h4l1-7 6-1 1-4h-7V3"/><circle cx="12" cy="11" r="2"/></svg>Trigger</button>
<button data-view="3" aria-pressed="false" title="Thumb saddle (4)"><svg viewBox="0 0 24 24"><path d="M8 3 3 10v7a2 2 0 1 0 4 0v-5q5-3 10 0v5a2 2 0 1 0 4 0v-7l-5-7M4 9q8-5 16 0"/></svg>Thumb</button>
<button data-view="4" aria-pressed="false" title="Clip cutaway (5)"><svg viewBox="0 0 24 24"><path d="M20 6v12h-3v-2H5v2l-3-4h12a2 2 0 0 0 0-4H2l3-4v2h12V6Z"/></svg><span>Clip<span class="desktop"> cutaway</span></span></button>
</nav></section>
<div id="cutNote"><b id="clipState"></b><br>Red highlights the printed clip. The hooks catch on the left. Point the longer corner of the head down to match the curve on the right.</div>
<section id="motion">
<span class="micro">Trigger travel</span>
<div><label for="fPull">Front <output id="fDist">0 mm</output></label><input aria-label="Front trigger travel in millimetres" id="fPull" type="range" min="0" max="18" value="0" step="0.1"></div>
<div><label for="rPull">Rear <output id="rDist">0 mm</output></label><input aria-label="Rear trigger travel in millimetres" id="rPull" type="range" min="0" max="18" value="0" step="0.1"></div>
</section>
<section class="spread"><label for="amount"><span id="spreadTitle">Explode</span> <output id="pct" for="amount">0%</output></label><input type="range" min="0" max="100" step="1" value="0" id="amount" aria-label="Exploded spacing">
<div class="ends"><button id="close">Together</button><button id="open">Apart</button></div></section>
<footer><b>Inspect a part</b>Choose a view, then select a part to see its name. Exploded spacing is illustrative.</footer>
</aside>
<main>
<div class="toolbar">
<div class="tools">
<button class="caption" id="front">Front</button><button class="caption" id="rear">Back</button>
</div>
<label class="finish" for="finish"><span>Fasteners</span>
<select id="finish" aria-label="Fastener finish" title="Fastener finish">
<option value="silver">Silver steel</option>
<option value="black" selected>Black oxide</option>
<option value="paint">Paint matched</option>
</select></label>
<div class="tools">
<button id="minus" aria-label="Zoom out" title="Zoom out"><svg viewBox="0 0 24 24"><path d="M5 12h14"/></svg></button>
<button id="plus" aria-label="Zoom in" title="Zoom in"><svg viewBox="0 0 24 24"><path d="M5 12h14M12 5v14"/></svg></button>
<button id="reset" aria-label="Reset assembly" title="Reset assembly (0)"><svg viewBox="0 0 24 24"><path d="M4 5v6h6M4 11a8 8 0 1 1 1 5"/></svg></button>
</div>
</div>
<div id="viewport"><div id="notice">Preparing the model…</div></div>
<div class="hint"><span class="desktop">Drag to rotate &nbsp;·&nbsp; Scroll to zoom &nbsp;·&nbsp; Shift-drag to pan</span><span id="mini">Drag to rotate · Pinch to zoom</span><div id="pick" aria-live="polite"></div></div>
</main>
/*THREE*/
<script>
(()=>{'use strict';
const T=THREE,$=s=>document.querySelector(s),port=$('#viewport'),V=T.Vector3;
let renderer;
try { renderer=new T.WebGLRenderer({antialias:true,alpha:true,powerPreference:'low-power'}); }
catch(e){$('#notice').textContent='Enable WebGL in your browser to inspect the 3D assembly.';return}
const canvas=renderer.domElement;
renderer.setPixelRatio(Math.min(2,devicePixelRatio||1));
canvas.tabIndex=0;
canvas.setAttribute('aria-label','Toytem 3D assembly. Use arrow keys to rotate, plus and minus to zoom and 0 to reset.');
port.append(canvas);
const scene=new T.Scene(),camera=new T.OrthographicCamera(-90,90,90,-90,1,3000);
scene.add(camera);
scene.add(new T.HemisphereLight(0xfffcf7,0xc1cfdb,1.55));
for(const [x,y,z,color,power] of [[-4,6,5,0xfff9ee,1.85],[4,1,2,0xe7f3ff,.8],[2,4,-5,0xe1edff,1.9],[-2,-4,0,0xffffff,.47]]){
 const light=new T.DirectionalLight(color,power);
 light.position.set(x,y,z);camera.add(light);camera.add(light.target)
}
const colors={body:0x2e353d,white:0xe1e5e4,ink:0xfffdf4,steel:0xa0a8af,nut:0x8b969f,red:0xce1c30,ribbon:0xb61b30,ribbon2:0xea3340,band:0xe5a050};
const parts=[];
const hardware=[];
function registerHardware(label,kind,geo,surface,lo,size){
 // Find the head even on mirrored screws. The axle has a taller socket cap.
 const p=geo.attributes.position,zone=new Uint8Array(p.count);
 if(kind==='steel'){
   const x=lo[0]+size[0]/2,y=lo[1]+size[1]/2;
   const radius=i=>Math.hypot(p.getX(i)-x,p.getY(i)-y);
   let rim=0;
   while(rim<p.count && radius(rim)<2.5)rim++;
   const front=p.getZ(rim)>lo[2]+size[2]/2;
   for(let i=0;i<p.count;i++){
     const depth=front?lo[2]+size[2]-p.getZ(i):p.getZ(i)-lo[2];
     if(depth>(label.includes(' axle ')?3.001:1.531))zone[i]=1;
     else if(radius(i)<(label.includes(' axle ')?1.62:1.33))zone[i]=2;
   }
 }
 const paint=label.includes(' axle ')||label.endsWith(' upper nut')?'white':
             label.includes(' screw ')?'red':'body';
 const tint=new T.BufferAttribute(new Float32Array(p.count*3),3);
 geo.setAttribute('color',tint);
 surface.color.setHex(0xffffff);surface.vertexColors=true;
 hardware.push({kind,surface,paint,zone,tint})
}
function finish(){
 const mode=$('#finish').value;
 for(const {kind,surface,paint,zone,tint} of hardware){
   const silver=mode==='silver',matched=mode==='paint';
   const base=silver?colors[kind]:0x22262c;
   const tones=[matched?colors[paint]:base,base,silver?0x343a42:0x07090c].map(hex=>new T.Color(hex));
   for(let i=0;i<zone.length;i++)tones[zone[i]].toArray(tint.array,i*3);
   tint.needsUpdate=true;
   surface.shininess=silver?55:matched?29:48;
   surface.specular.setHex(silver?0x565a60:matched?0x14191f:0x363c42)
 }
 request()
}
$('#finish').onchange=finish;
function bytes(s,format){const b=atob(s),a=new Uint8Array(b.length);for(let i=0;i<b.length;i++)a[i]=b.charCodeAt(i);return new format(a.buffer)}
const regions=[[-Infinity,Infinity],[-27,Infinity],[-102,-36],[-Infinity,-106],[-Infinity,Infinity]];
const sectionStart=/*SECTION*/;
const [rootX,shoulderX,clipY,tipPress,freeAt,squeezedAt]=/*FORK*/;
for(const [label,mat,move,lo,size,vb,fb] of /*MESHES*/){
 const v=bytes(vb,Uint16Array),p=new Float32Array(v.length),ix=bytes(fb,v.length/3<65536?Uint16Array:Uint32Array);
 const boxes=regions.map(()=>new T.Box3()),point=new V();
 for(let i=0;i<v.length;i+=3){
   for(let j=0;j<3;j++)p[i+j]=lo[j]+v[i+j]*size[j]/65535;
   point.fromArray(p,i);
   boxes.forEach((box,k)=>{if(point.y>=regions[k][0]&&point.y<=regions[k][1])box.expandByPoint(point)});
 }
 const bounds=boxes.map(b=>{
  const a=[];if(!b.isEmpty())for(let i=0;i<8;i++)a.push(new V(i&1?b.max.x:b.min.x,i&2?b.max.y:b.min.y,i&4?b.max.z:b.min.z));
  return a;
 });
 const geo=new T.BufferGeometry();geo.setAttribute('position',new T.BufferAttribute(p,3));geo.setIndex(new T.BufferAttribute(ix,1));
 const metal=mat==='steel'||mat==='nut',surface=new T.MeshPhongMaterial({color:colors[mat]||0x62646a,flatShading:true,shininess:metal?55:29,specular:metal?0x565a60:0x14191f,side:T.DoubleSide});
 if(metal)registerHardware(label,mat,geo,surface,lo,size);
 const mesh=new T.Mesh(geo,surface);
 mesh.name=label;scene.add(mesh);
 const cut=parts.length>=sectionStart;
 const fork=cut&&label==='Snap clip'?p.slice():null;
 parts.push({mesh,cut,fork,offset:new V(...move),bounds,band:mat==='band'?p.slice():null,motion:new V()});
}
$('#notice').hidden=true;
const clamp=(v,l,h)=>Math.max(l,Math.min(h,v));
const angles=[[.58,.19],[.57,.37],[.39,.27],[.65,-.21],[0,0]];
const ray=new T.Raycaster(),cursor=new T.Vector2();
let az,el,view,zoom,panX,panY,amount=0,selected=null,w,h,unit,frame=0;
const rad=Math.PI/180, pitch=74.57737926793693;
function drive(pull){
 const distance=64+pull;
 let lo=-88,hi=-4;
 function crank(a){
   const x=9.506095420643543,y=11.147046687514138,c=Math.cos(a*rad),s=Math.sin(a*rad);
   return [x*c-y*s,x*s+y*c]
 }
 for(let i=0;i<45;i++){
   const a=(lo+hi)/2,[x,y]=crank(a);
   if(Math.sqrt(pitch*pitch-(x-14.5)**2)-y>distance)lo=a;else hi=a
 }
 const angle=(lo+hi)/2,[x,y]=crank(angle);
 return {angle:angle*rad,tilt:Math.atan2(14.5-x,distance+y)}
}
const home=drive(0);
function pullTrigger(rear,d){
 const id=rear?'r':'f',pose=drive(d);
 $('#'+id+'Dist').textContent=d+' mm';
 $('#'+id+'Pull').value=d;
 for(const part of parts){
   if(part.cut)continue;
   const {mesh,band,motion}=part,name=mesh.name;
   if(name.startsWith('Rear')!==rear)continue;
   const hand=name.includes(' left ')?-1:1,p=mesh.geometry.attributes.position;
   if(name.endsWith(' lobe')||name.includes(' upper ')){
     mesh.rotation.z=hand*(pose.angle-home.angle)
   }else if(name.endsWith(' link')){
     const angle=hand*(pose.tilt-home.tilt),px=14.5*hand;
     mesh.rotation.z=angle;
     motion.set(px,-64,0).applyAxisAngle(new V(0,0,1),angle).multiplyScalar(-1).add(new V(px,-64-d,0))
   }else if(name.endsWith(' trigger')||name.includes(' lower ')||name.startsWith('Emblem')){
     motion.y=-d
   }else if(band){
     for(let j=1;j<band.length;j+=3)p.array[j]=band[j]-d*clamp((-band[j]-44)/20,0,1);
     p.needsUpdate=true;mesh.geometry.computeBoundingSphere()
   }else continue;
   const boxes=regions.map(()=>new T.Box3()),v=new V();
   for(let j=0;j<p.count;j++){
     v.fromBufferAttribute(p,j).applyQuaternion(mesh.quaternion).add(motion);
     for(let k=0;k<regions.length;k++)if(v.y>=regions[k][0]&&v.y<=regions[k][1])boxes[k].expandByPoint(v);
   }
   part.bounds=boxes.map(b=>{
     const a=[];if(!b.isEmpty())for(let i=0;i<8;i++)a.push(new V(i&1?b.max.x:b.min.x,i&2?b.max.y:b.min.y,i&4?b.max.z:b.min.z));
     return a;
   })
 }
 request()
}
$('#fPull').oninput=e=>pullTrigger(false,+e.target.value);
$('#rPull').oninput=e=>pullTrigger(true,+e.target.value);
// Schematic reversal of insertion. Show the squeeze before withdrawing,
// and release the prongs again after both lead ramps leave the slot.
function moveClip(mesh,positions,offset){
 const x=amount<.1?amount*3:.3+(amount-.1)*(offset.x-.3)/.9;
 mesh.position.set(x,0,0);
 const press=Math.min(1,amount*10,clamp((freeAt-x)/(freeAt-squeezedAt),0,1));
 const attr=mesh.geometry.attributes.position;
 for(let i=0;i<attr.count;i++){
   const u=clamp((rootX-positions[3*i])/(rootX-shoulderX),0,1);
   const y=positions[3*i+1];
   attr.setY(i,y+Math.sign(y-clipY)*tipPress*(1-press)*u*u*(3-u)/2)
 }
 attr.needsUpdate=true;mesh.geometry.computeBoundingSphere();
}
function draw(){
 frame=0;
 const dir=new V(Math.sin(az)*Math.cos(el),Math.sin(el),Math.cos(az)*Math.cos(el));
 const right=new V(Math.cos(az),0,-Math.sin(az)),up=new V().crossVectors(dir,right);
 let left=Infinity,top=-Infinity,bottom=Infinity,r=-Infinity,near=-Infinity,far=Infinity;
 const temp=new V();
 for(const {mesh,offset,bounds,motion,cut,fork} of parts){
    mesh.visible=cut===(view===4);
    if(!mesh.visible)continue;
    const spreadOffset=mesh.position.copy(offset).multiplyScalar(amount);
    if(fork)moveClip(mesh,fork,offset);
    else if(mesh.name==='Snap clip')spreadOffset.x=offset.x*clamp(amount/.4,0,1);
    // Take the clip out first. Slide the loop clear toward the logo.
    if(offset.y<0 && /^(Thumb|TOYTEM|Ribbon)/.test(mesh.name)){
      spreadOffset.z=offset.z*clamp((amount-.4)/.38,0,1);
      spreadOffset.y=offset.y*clamp((amount-.78)/.22,0,1);
    }
    for(const v of bounds[view]){
      temp.addVectors(v,spreadOffset);
      const x=temp.dot(right),y=temp.dot(up),z=temp.dot(dir);
      left=Math.min(x,left);r=Math.max(r,x);bottom=Math.min(bottom,y);top=Math.max(top,y);
      near=Math.max(near,z);far=Math.min(far,z);
    }
    mesh.position.add(motion);
 }
 unit=Math.max((r-left)/w,(top-bottom)/h)*1.085/zoom;
 const center=new V().addScaledVector(right,(r+left)/2+panX).addScaledVector(up,(top+bottom)/2+panY).addScaledVector(dir,(near+far)/2);
 camera.position.copy(center).addScaledVector(dir,1100);camera.up.copy(up);camera.lookAt(center);
 camera.left=-unit*w/2;camera.right=unit*w/2;camera.bottom=-unit*h/2;camera.top=unit*h/2;camera.updateProjectionMatrix();
 renderer.render(scene,camera);
}
function request(){if(!frame)frame=requestAnimationFrame(draw)}
function resize(){w=Math.max(1,port.clientWidth);h=Math.max(1,port.clientHeight);renderer.setSize(w,h,false);request()}
function highlight(obj){
 if(selected)selected.material.emissive.setHex(0);
 selected=obj;
 if(selected)selected.material.emissive.setHex(0x623106);
 $('#pick').textContent=selected?selected.name:'';
 request()
}
function recenter(){zoom=1;panX=panY=0;request()}
function choose(k){
 view=k;[az,el]=angles[k];
 document.body.classList.toggle('cut',k===4);
 $('#spreadTitle').textContent=k===4?'Withdraw':'Explode';
 $('#close').textContent=k===4?'Seated':'Together';
 $('#open').textContent=k===4?'Removed':'Apart';
 $('#amount').setAttribute('aria-label',k===4?'Clip withdrawal':'Exploded spacing');

 for(const b of document.querySelectorAll('[data-view]'))b.setAttribute('aria-pressed',+b.dataset.view===view?'true':'false');
 highlight(null);recenter()
}
function spread(v){
 amount=+v/100;
 $('#clipState').textContent=amount===0?'Latched':amount<=.1?'Pinch both tips':amount<.1+.9*(freeAt-.3)/34.7?'Passing through the joint':'Insert from the right';
 $('#amount').value=v;$('#pct').textContent=v+'%';recenter()}
function reset(){pullTrigger(false,0);pullTrigger(true,0);spread(0);choose(0)}
function magnify(f){zoom=clamp(zoom*f,.35,7);request()}
function orbit(dx,dy){az-=dx;el=clamp(el+dy,-1.52,1.52);request()}
for(const b of document.querySelectorAll('[data-view]'))b.onclick=()=>choose(+b.dataset.view);
$('#plus').onclick=()=>magnify(1.24);$('#minus').onclick=()=>magnify(1/1.24);
$('#reset').onclick=reset;$('#front').onclick=()=>{az=el=0;recenter()};$('#rear').onclick=()=>{az=Math.PI;el=0;recenter()};
$('#amount').oninput=e=>spread(e.target.value);$('#close').onclick=()=>spread(0);$('#open').onclick=()=>spread(100);
function pick(e){
 const b=canvas.getBoundingClientRect();cursor.set(2*(e.clientX-b.left)/b.width-1,1-2*(e.clientY-b.top)/b.height);
 ray.setFromCamera(cursor,camera);
 const obj=ray.intersectObjects(parts.filter(p=>p.mesh.visible).map(p=>p.mesh),false)[0]?.object;
 highlight(obj===selected?null:obj);
}
const active=new Map();let drag=0;
const distance=()=>{const [a,b]=[...active.values()];return Math.hypot(a.x-b.x,a.y-b.y)};
canvas.onpointerdown=e=>{canvas.setPointerCapture(e.pointerId);active.set(e.pointerId,{x:e.clientX,y:e.clientY});drag=active.size>1?100:0};
canvas.onpointermove=e=>{
 const a=active.get(e.pointerId);if(!a)return;
 const dx=e.clientX-a.x,dy=e.clientY-a.y,old=active.size===2?distance():0;
 drag+=Math.hypot(dx,dy);a.x=e.clientX;a.y=e.clientY;
 if(old>0){magnify(distance()/old);return}
 if(e.shiftKey||e.buttons===2){panX-=dx*unit;panY+=dy*unit;request()}
 else orbit(dx*.008,dy*.008)
};
canvas.onpointerup=e=>{active.delete(e.pointerId);if(drag<5)pick(e)};
canvas.onpointercancel=canvas.onlostpointercapture=e=>active.delete(e.pointerId);
canvas.oncontextmenu=e=>e.preventDefault();
canvas.addEventListener('wheel',e=>{e.preventDefault();magnify(Math.exp(-clamp(e.deltaY*(e.deltaMode?16:1),-165,165)*.0025))},{passive:false});
window.addEventListener('keydown',e=>{
 if(e.altKey||e.ctrlKey||e.metaKey||['INPUT','SELECT'].includes(e.target.tagName))return;
 const a={'0':reset,'1':()=>choose(0),'2':()=>choose(1),'3':()=>choose(2),'4':()=>choose(3),'5':()=>choose(4),
 '+':()=>magnify(1.18),'=':()=>magnify(1.18),'-':()=>magnify(1/1.18),Escape:()=>highlight(null),
 ArrowLeft:()=>orbit(-.15,0),ArrowRight:()=>orbit(.15,0),ArrowUp:()=>orbit(0,.15),ArrowDown:()=>orbit(0,-.15)}[e.key];
 if(a){a();e.preventDefault()}
});
new ResizeObserver(resize).observe(port);resize();reset();finish();
if(location.hash==='#clip')choose(4);
})();
</script></body></html>"""
