"""Three simultaneous views of the B4 concealed cable / roller concept."""

from .demo import OUT, main

SCENE = """i=>{
 const sheet=document.createElement('canvas');sheet.width=1120;sheet.height=680;
 const pen=sheet.getContext('2d'),d=data.frames[i];
 pen.fillStyle='#f6f8fa';pen.fillRect(0,0,1120,680);
 pen.fillStyle='#e8eef4';pen.fillRect(346,0,382,680);
 function label(text,x,y,size=18,color='#163656',bold=true){
   pen.fillStyle=color;pen.font=(bold?'bold ':'')+size+'px Arial';pen.fillText(text,x,y)
 }
 function place(v,cx,cy,H,ry,rx,rz,left,end,bottom){
   view=v;yaw=ry;pitch=rx;roll=rz;$('angle').value=i;draw();
   body.position.y=cy;
   cam.left=-H*cx/680;cam.right=H*(1120-cx)/680;cam.top=H/2;cam.bottom=-H/2;
   cam.updateProjectionMatrix();r.render(scene,cam);
   pen.save();pen.beginPath();pen.rect(left,69,end-left,bottom-69);pen.clip();
   pen.drawImage(canvas,0,0,1120,680);pen.restore()
 }
 place('whole',169,86,278,1.06,.14,-.20,0,346,626);
 place('cable',535,48,209,.435,.08,0,346,728,611);
 place('heel',876,11,88,.035,.03,0,728,1120,493);
 label('B4  /  Concealed',27,43,26);label('Four cable paths',371,43,26);label('Roller return',753,43,26);
 label('Trigger travel',372,617,17,'#476581',false);label(d.stroke.toFixed(2)+' mm',372,650,27);
 label('Spring compression',756,540,17,'#476581',false);label(d.load.toFixed(2)+' mm',756,573,27);
 label('The curved heel presses on',756,616,19,'#344f6b',false);
 label('the small orange roller.',756,641,19,'#344f6b',false);
 label('CAD concept · Souvenir only',24,647,16,'#476581',false);
 return sheet.toDataURL('image/png').split(',')[1]
}"""
if __name__ == "__main__":
    main(OUT / "concealed", SCENE)
