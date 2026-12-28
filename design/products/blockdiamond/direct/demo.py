"""Capture the full cam, local return and direct leads in the same motion."""

from pathlib import Path

from ..demo import main

SCENE = """i=>{
 const sheet=document.createElement('canvas');sheet.width=1120;sheet.height=680;
 const pen=sheet.getContext('2d'),d=data.frames[i];
 pen.fillStyle='#f7f8f7';pen.fillRect(0,0,1120,680);
 pen.fillStyle='#e6ecf4';pen.fillRect(342,0,417,680);
 function label(s,x,y,sz=18,c='#163452',bold=true){
  pen.fillStyle=c;pen.font=(bold?'bold ':'')+sz+'px Arial';pen.fillText(s,x,y)
 }
 function place(v,cx,cy,H,ry,rx,rz,left,end,top,bottom,show){
  view=v;yaw=ry;pitch=rx;roll=rz;$('angle').value=i;$('reveal').checked=show;draw();
  body.position.y=cy;cam.left=-H*cx/680;cam.right=H*(1120-cx)/680;cam.top=H/2;cam.bottom=-H/2;
  cam.updateProjectionMatrix();r.render(scene,cam);
  pen.save();pen.beginPath();pen.rect(left,top,end-left,bottom-top);pen.clip();
  pen.drawImage(canvas,0,0,1120,680);pen.restore();
 }
 place('whole',171,76,241,1.09,.18,-.18,0,342,57,626,false);
 place('cable',550,42,172,1.16,.05,0,342,759,76,568,true);
 place('ring',940,6,100,.15,.08,0,759,1120,82,515,true);
 label('B4  /  Blue .3',24,42,26);
 label('Four direct cables',366,42,26);
 label('O-ring return',782,42,26);
 label('Two crimps under the grip',368,70,16,'#425673',false);
 label('Both caps removed',784,70,16,'#425673',false);
 label('Trigger travel',368,586,17,'#456181',false);label(d.travel.toFixed(2)+' mm',368,625,32);
 label('Cover length',562,586,17,'#456181',false);label('27.60 mm',562,625,32);
 label('Ring extension',784,554,17,'#456181',false);label(d.stretch.toFixed(1)+'%',784,596,32);
 label('Orange shows the return ring.',784,638,17,'#486075',false);
 label('CAD motion  /  Souvenir only',22,647,16,'#435f74',false);
 return sheet.toDataURL('image/png').split(',')[1]
}"""
if __name__ == "__main__":
    main(Path(__file__).resolve().parents[4] / "build/blockdiamond/direct", SCENE)
