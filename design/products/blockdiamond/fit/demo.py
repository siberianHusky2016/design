"""Screw side, nut side and the complete souvenir on a common stroke."""

from pathlib import Path

from ..demo import main

SCENE = """i=>{
const sheet=document.createElement('canvas');sheet.width=1120;sheet.height=680;
const ctx=sheet.getContext('2d'), d=data.frames[i];
ctx.fillStyle='#f7f8f7';ctx.fillRect(0,0,1120,680);
ctx.fillStyle='#e7eff5';ctx.fillRect(373,0,374,680);
function label(s,x,y,sz=18,c='#133450',bold=true){
 ctx.fillStyle=c;ctx.font=(bold?'bold ':'')+sz+'px Arial';ctx.fillText(s,x,y)
}
function place(v,cx,cy,H,ry,rx,rz,trace){
 view=v;yaw=ry;pitch=rx;roll=rz;$('angle').value=i;$('reveal').checked=false;$('trace').checked=trace;draw();
 body.position.y=cy;cam.left=-cx*H/680;cam.right=(1120-cx)*H/680;cam.top=H/2;cam.bottom=-H/2;
 cam.updateProjectionMatrix();r.render(scene,cam);
 ctx.save();ctx.beginPath();ctx.rect(cx-185,84,370,v==='whole'?552:452);ctx.clip();
 ctx.drawImage(canvas,0,0,1120,680);ctx.restore();
}
place('whole',186,81,265,1.10,.11,-.14,false);
place('sleeve',560,55.5,116,1.23,.06,0,false);
place('ring',934,3,101,Math.PI-.05,.02,0,true);
label('B4  /  Blue .3',24,43,26);label('Study 10',24,72,17,'#425673',false);
label('48 mm trigger',395,43,25);label('Slim spiral and fixed guide',395,72,17,'#425673',false);
label('Nut side',768,43,25);label('Outer O-ring highlighted in orange',768,72,16,'#425673',false);
label('Trigger travel',395,575,17,'#435f74',false);label(d.travel.toFixed(2)+' mm',395,616,32);
label('O-ring stretch',768,575,17,'#435f74',false);label(d.stretch.toFixed(1)+'%',768,616,32);
label('CAD motion  /  Souvenir only',24,656,15,'#435f74',false);
return sheet.toDataURL('image/png').split(',')[1]
}"""

if __name__ == "__main__":
    main(Path(__file__).resolve().parents[4] / "build/blockdiamond/fit", SCENE)
