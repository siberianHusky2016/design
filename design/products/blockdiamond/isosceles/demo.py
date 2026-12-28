"""A matched pair of axle views and a cutaway of the working O-ring."""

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
function place(which,cx,cut){
 view='ring';yaw=0;pitch=0;roll=0;$('angle').value=i;$('reveal').checked=cut;
 if(revision!==which)switchTo(which);else draw();
 body.position.y=5;cam.left=-cx/6.8;cam.right=(1120-cx)/6.8;cam.top=50;cam.bottom=-50;
 cam.updateProjectionMatrix();r.render(scene,cam);
 ctx.save();ctx.beginPath();ctx.rect(cx-185,96,370,456);ctx.clip();
 ctx.drawImage(canvas,0,0,1120,680);ctx.restore();
}
place(0,186,false);place(1,560,false);place(1,934,true);
for(const x of [186,560]){
 ctx.strokeStyle='#f9ac4d';ctx.lineWidth=1.4;ctx.setLineDash([5,4]);ctx.beginPath();ctx.moveTo(x,261);ctx.lineTo(x,521);ctx.stroke();
}
ctx.setLineDash([]);
label('Study 06',24,43,25);label('Offset guard',24,72,17,'#425673',false);
label('Study 07',395,43,25);label('Isosceles guard',395,72,17,'#425673',false);
label('Under the guard',768,43,25);label('Orange shows the outer O-ring.',768,72,17,'#425673',false);
label('Tip offset',24,585,16,'#435f74',false);label('3.70 mm',24,624,31);
label('Tip offset',395,585,16,'#435f74',false);label('0.00 mm',395,624,31,'#006958');
label('Lobe turn',768,585,16,'#435f74',false);label(i+'°',768,624,31);
label('Trigger travel',898,585,16,'#435f74',false);label(d.travel.toFixed(2)+' mm',898,624,31);
label('B4   /   Blue .3      ·      CAD motion      ·      Souvenir only',24,661,14,'#435f74',false);
return sheet.toDataURL('image/png').split(',')[1]
}"""

if __name__ == "__main__":
    main(Path(__file__).resolve().parents[4] / "build/blockdiamond/isosceles", SCENE)
