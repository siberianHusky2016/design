"""Compare round and rounded-square windings at exactly the same stroke."""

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
 ctx.save();ctx.beginPath();ctx.rect(cx-185,84,370,v==='whole'?552:469);ctx.clip();
 ctx.drawImage(canvas,0,0,1120,680);ctx.restore();
}
place('whole',186,72,243,1.04,.15,-.22,false);
changeShape(0);place('sleeve',560,58,123,.97,.10,0,false);
changeShape(1);place('sleeve',934,58,123,.97,.10,0,false);
label('B4  /  Blue .3',24,43,26);label('Study 09',24,72,17,'#425673',false);
label('08  /  Round',395,43,25);label('15.6 mm outside diameter',395,72,17,'#425673',false);
label('09  /  Rounded square',768,43,25);label('14.8 mm across flats',768,72,17,'#425673',false);
label('Trigger travel',395,575,17,'#435f74',false);label(d.travel.toFixed(2)+' mm',395,616,32);
label('Spiral length',768,575,17,'#435f74',false);label((data.free+d.travel).toFixed(2)+' mm',768,616,32);
label('CAD motion  /  Souvenir only',24,656,15,'#435f74',false);
return sheet.toDataURL('image/png').split(',')[1]
}"""

if __name__ == "__main__":
    main(Path(__file__).resolve().parents[4] / "build/blockdiamond/square", SCENE)
