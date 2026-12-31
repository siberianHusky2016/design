"""Side-by-side preview from the same geometry and motion as the offline viewer."""

import base64
import os
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import sync_playwright

from .make import OUTPUT

FRAME = """t=>{
    const out=document.createElement("canvas");
    out.width=880;out.height=452;
    const g=out.getContext("2d");
    g.fillStyle="#f6f6f1";g.fillRect(0,0,880,452);
    elapsed=3000;
    Object.assign(view,cycleAt(t),{mode:"desk",clip:false,inside:false,yaw:-5,tilt:-3,zoom:1.18,cover:0,release:false});
    draw(438,342,1.5);
    g.drawImage(canvas,0,60,438,342);
    Object.assign(view,{yaw:180,tilt:0,zoom:.965,release:true});
    draw(430,342,1.5);
    g.drawImage(canvas,450,60,430,342);
    g.fillStyle="#e2e4dd";g.fillRect(438,60,12,342);
    g.fillStyle="#f6f6f1";g.fillRect(439,60,10,342);
    g.font="bold 21px Arial";g.fillStyle="#19332e";
    g.fillText(t<.19?"The cam carries the folded handle":t<.5?"The handle unfolds freely":
        t<.72?"The pin pushes on the shoulder":t<.85?"The handle and cam turn together":
        "The spring folds the handle",22,38);
    g.font="bold 14px Arial";g.fillStyle="#59635e";
    g.textAlign="right";g.fillText("GRIGRI   /   V3     ·     DESK MODEL",854,37);
    g.textAlign="left";g.font="bold 16px Arial";g.fillStyle="#344a44";
    g.fillText("Front",22,433);g.fillText("Rear cutaway",462,433);
    g.font="16px Arial";
    g.fillText("Cam  "+Math.round(view.rotor*.4)+"°",124,433);
    g.fillText("Handle on cam  "+Math.round(view.handle*1.74)+"°",244,433);
    function key(x,text,color){
        g.fillStyle=color;g.beginPath();g.arc(x,427,6,0,2*Math.PI);g.fill();
        g.fillStyle="#344a44";g.fillText(text,x+14,433);
    }
    key(606,"Handle pin","#e8612e");key(730,"Fixed shoulder","#24885e");
    return out.toDataURL("image/png").split(",")[1]
}"""


def run():
    with TemporaryDirectory() as folder, sync_playwright() as pw:
        browser = pw.chromium.launch(
            executable_path=os.getenv("CHROMIUM_BIN"),
            args=[
                "--enable-unsafe-swiftshader",
                "--use-gl=angle",
                "--use-angle=swiftshader",
            ],
        )
        page = browser.new_page(offline=True)
        page.goto((OUTPUT / "grigri.html").as_uri())
        page.wait_for_function("!!window.studio")
        for i in range(108):
            frame = base64.b64decode(page.evaluate(FRAME, i / 107))
            (Path(folder) / f"{i:03}.png").write_bytes(frame)
        browser.close()
        subprocess.run(
            [
                os.environ.get("FFMPEG", "ffmpeg"),
                "-loglevel",
                "error",
                "-y",
                "-framerate",
                "15",
                "-i",
                str(Path(folder) / "%03d.png"),
                "-filter_complex",
                "split[a][b];[a]palettegen=stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=4",
                "-loop",
                "0",
                str(OUTPUT / "motion.gif"),
            ],
            check=True,
        )


if __name__ == "__main__":
    run()
