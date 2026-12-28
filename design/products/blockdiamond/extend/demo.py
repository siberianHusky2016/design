"""Capture the full cam, spiral extension and cable motion in the same motion."""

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
 place('whole',171,76,241,1.12,.14,-.17,0,342,57,626,false);
 place('sleeve',548,57,127,1.21,0,0,342,759,82,568,false);
 place('cable',937,42,175,1.18,.045,0,759,1120,82,580,true);
 label('B4   /   Blue .3',24,42,26);
 label('Extending spiral',366,42,26);
 label('Cable travel',782,42,26);
 label('The guide stays pinned to the rail.',368,70,16,'#425673',false);
 label('Dots follow the wires.',784,70,16,'#425673',false);
 const seat=340+(41.4-57)*680/127,bar=340+(69+d.travel-57)*680/127;
 pen.strokeStyle='#10685e';pen.lineWidth=1.6;pen.beginPath();
 pen.moveTo(607,seat);pen.lineTo(659,seat);pen.lineTo(659,bar);pen.lineTo(607,bar);pen.stroke();
 pen.fillStyle='#e6ecf4';pen.fillRect(615,(seat+bar)/2-13,110,26);
 label((data.free+d.travel).toFixed(2)+' mm',619,(seat+bar)/2+6,18,'#136a60');
 label('Turn gap',368,593,17,'#456181',false);
 label((data.gap+d.travel/data.active).toFixed(2)+' mm',368,632,30);
 label('Trigger travel',558,593,17,'#456181',false);
 label(d.travel.toFixed(2)+' mm',558,632,30);
 label('Four cables through the fixed guide',782,602,17,'#365674',false);
 label('Two crimps under the grip',782,632,17,'#365674',false);
 label('CAD motion  /  Souvenir only',22,647,16,'#435f74',false);
 return sheet.toDataURL('image/png').split(',')[1]
}"""
if __name__ == "__main__":
    main(Path(__file__).resolve().parents[4] / "build/blockdiamond/extend", SCENE)
