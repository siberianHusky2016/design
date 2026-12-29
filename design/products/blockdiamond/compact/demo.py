"""Show both the complete family and the O-ring mechanism at matched scales."""

import os
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from ..demo import main

OUT = Path(__file__).resolve().parents[4] / "build/blockdiamond/compact"

SCENE = """i=>{
const section=SECTION;
const sheet=document.createElement('canvas');sheet.width=1120;sheet.height=680;
const ctx=sheet.getContext('2d');
ctx.fillStyle='#f7f8f7';ctx.fillRect(0,0,1120,680);
ctx.fillStyle='#e7eff5';ctx.fillRect(373,0,374,680);
function label(s,x,y,sz,c='#133450',bold=true){
 ctx.fillStyle=c;ctx.font=(bold?'bold ':'')+sz+'px Arial';ctx.fillText(s,x,y)
}
view=section?'ring':'whole';$('reveal').checked=section;$('trace').checked=section;
const H=section?100:286;
for(const m of models){
 pose(m,i);
 m.base.position.x=(m.n-1)*1120/3*H/680;
 m.body.position.y=section?13:84;
 m.base.rotation.set(section?.025:.105,section?-.095:-.88,section?0:-.045,'ZXY')
}
cam.left=-560*H/680;cam.right=-cam.left;cam.top=H/2;cam.bottom=-H/2;
cam.updateProjectionMatrix();r.render(scene,cam);
ctx.save();ctx.beginPath();ctx.rect(0,85,1120,section?428:503);ctx.clip();
ctx.drawImage(canvas,0,0,1120,680);ctx.restore();
for(const {data,n} of models){
 const x=25+n*1120/3,d=data.frames[i];
 ctx.fillStyle=data.color;ctx.fillRect(x,27,6,40);
 label(data.name,x+17,46,25);
 label(section?'Outer O-ring in teal · Caps hidden':'BlockDiamond B4   /   Same scale',x+17,70,16,'#425673',false);
 const y=section?565:618;
 label(d.span.toFixed(2)+' mm',x,y,26);
 label('lobe span',x+139,y,17,'#425673',false);
 if(section){
  label(d.travel.toFixed(2)+' mm travel',x,y+41,18);
  label(d.stretch.toFixed(1)+'% stretch',x+169,y+41,18,'#09615f');
 }
}
label('STUDY 11    /    CAD motion',24,659,15,'#445e70',false);
label('Souvenir only. Never for climbing or load support.',765,659,15,'#445e70',false);
return sheet.toDataURL('image/png').split(',')[1]
}"""


def demo():
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        (folder / "index.html").symlink_to(OUT / "index.html")
        for name, flag in [("whole", "false"), ("head", "true")]:
            main(folder, SCENE.replace("SECTION", flag))
            (folder / "motion.mp4").rename(folder / (name + ".mp4"))
        (folder / "clips.txt").write_text("file whole.mp4\nfile head.mp4\n")
        subprocess.run(
            [
                os.environ.get("FFMPEG", "ffmpeg"),
                "-loglevel",
                "error",
                "-y",
                "-f",
                "concat",
                "-i",
                "clips.txt",
                "-c",
                "copy",
                "-movflags",
                "+faststart",
                str(OUT / "motion.mp4"),
            ],
            check=True,
            cwd=folder,
        )


if __name__ == "__main__":
    demo()
