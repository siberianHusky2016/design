"""Film two views of the real CAD motion. Requires Playwright, Chromium and FFmpeg."""

import base64
import os
import subprocess
from math import cos, pi
from pathlib import Path

from playwright.sync_api import sync_playwright

OUT = Path(__file__).resolve().parents[3] / "build" / "blockdiamond"
DRAW = """i=>{
 const page=document.createElement('canvas');page.width=1120;page.height=680;
 const pen=page.getContext('2d'),v=cad.steps[i].values;
 pen.fillStyle='#eef2f7';pen.fillRect(0,0,1120,680);
 pen.fillStyle='#fbfbf7';pen.fillRect(352,0,768,680);
 function text(s,x,y,font,col='#183450'){pen.fillStyle=col;pen.font=font;pen.fillText(s,x,y)}
 function rule(x,y,l){pen.fillStyle='#afbecb';pen.fillRect(x,y,l,1)}
 function place(viewName,cx,mid,worldH,yawValue,tiltValue,rz){
    view=viewName; yaw=yawValue;tilt=tiltValue;roll=rz;
    $('stroke').value=i;draw();
    g.position.y=mid;const height=worldH/2;
    cam.left=-height*cx/340;cam.right=height*(1120-cx)/340;cam.top=height;cam.bottom=-height;
    cam.updateProjectionMatrix();r.render(scene,cam);
    pen.drawImage(canvas,0,0,1120,680)
 }
 place('whole',177,82,234,1.05,.18,-.23);
 pen.save();pen.beginPath();pen.rect(353,65,395,540);pen.clip();
 place('return',538,40,171,.25,.14,0);
 pen.restore();
 text('BLOCKDIAMOND   /   B4',26,40,'bold 17px monospace','#205395');
 text('Blue .3',25,79,'bold 34px Arial');
 text('ONE LOBE    /    CUTAWAY',390,42,'bold 17px monospace','#205395');
 text('Spring return',768,108,'bold 37px Arial');
 text('One coil drives four pins.',769,145,'20px Arial','#415976');
 rule(770,173,307);
 for(const [j,pair] of [[v.stroke_mm,'Trigger travel'],[v.compression_mm,'Spring compression'],[v.span_mm,'Lobe span']].entries()){
  const y=237+j*120;
  text(pair[0].toFixed(2)+' mm',768,y,'bold 38px Arial',j===1?'#9c5312':'#173f75');
  text(pair[1],770,y+29,'19px Arial','#415976');
  rule(770,y+53,307);
 }
 text('Amber shows the pin and coil.',768,577,'17px Arial','#764311');
 text('CAD motion   /   Unprinted souvenir',23,658,'15px Arial','#455971');
 text('Never for climbing or load support',770,658,'16px Arial','#455971');
 return page.toDataURL('image/png').split(',')[1]
}"""


def main(output=OUT, draw=DRAW):
    with sync_playwright() as pw:
        b = pw.chromium.launch(args=["--enable-unsafe-swiftshader"])
        q = b.new_page(viewport={"width": 1120, "height": 680}, offline=True)
        q.goto((output / "index.html").as_uri())
        q.wait_for_function("window.ready===true")
        q.evaluate(
            """()=>{stage.style.position='absolute';stage.style.width='1120px';stage.style.height='680px';r.setPixelRatio(1);resize()}"""
        )
        frames = [base64.b64decode(q.evaluate(draw, i)) for i in range(47)]
        b.close()
    seq = (
        [0] * 8
        + [round(23 * (1 - cos(k * pi / 50))) for k in range(51)]
        + [46] * 18
        + [round(23 * (1 + cos(k * pi / 38))) for k in range(39)]
        + [0] * 9
    )
    path = output / "motion.mp4"
    cmd = [
        os.environ.get("FFMPEG", "ffmpeg"),
        "-loglevel",
        "error",
        "-y",
        "-framerate",
        "25",
        "-f",
        "image2pipe",
        "-c:v",
        "png",
        "-i",
        "pipe:0",
        "-c:v",
        "libx264",
        "-crf",
        "16",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        str(path),
    ]
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as proc:
        for i in seq:
            proc.stdin.write(frames[i])
    assert proc.returncode == 0


if __name__ == "__main__":
    main()
