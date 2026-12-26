"""Copy phone photos and clips into a print entry without their metadata.

    python print-log/add_photos.py 2026-12-26-toytem-v4.1-red ~/Downloads/IMG_28*.HEIC

iPhone files carry the GPS position of the room they were taken in, and this
repository is public. Photos become 1600 px JPEGs. Clips become silent 720p MP4s.
Look at each result before you commit it: keys, screens, labels and faces stay
visible. --mask blanks a rectangle given as fractions of the width and height.
"""

import argparse
import shutil
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps

LOG = Path(__file__).parent
CLIPS = {".mov", ".mp4", ".m4v"}


def photo(source, target, masks):
    if source.suffix.lower() in {".heic", ".heif"}:
        from pillow_heif import register_heif_opener

        register_heif_opener()
    with Image.open(source) as original:
        image = ImageOps.exif_transpose(original).convert("RGB")
    image.thumbnail((1600, 1600))
    for left, top, right, bottom in masks:
        w, h = image.size
        ImageDraw.Draw(image).rectangle((left * w, top * h, right * w, bottom * h), fill="#d0d0d0")
    # A new image holds pixels only, so no EXIF, GPS or colour profile is saved.
    clean = Image.new("RGB", image.size)
    clean.paste(image)
    clean.save(target, quality=82, optimize=True)


def clip(source, target, crop, ffmpeg):
    filters = [f"crop={crop}"] if crop else []
    filters.append("scale=-2:'min(720,ih)'")
    subprocess.run(
        [ffmpeg, "-loglevel", "error", "-y", "-i", source, "-map", "0:v:0", "-map_metadata", "-1"]
        + ["-vf", ",".join(filters), "-c:v", "libx264", "-crf", "26", "-pix_fmt", "yuv420p"]
        + ["-movflags", "+faststart", target],
        check=True,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("entry", help="folder name under print-log/")
    parser.add_argument("files", nargs="+", type=Path)
    parser.add_argument("--mask", action="append", default=[], metavar="L,T,R,B")
    parser.add_argument("--crop", help="ffmpeg crop for clips, such as iw:ih*0.7:0:ih*0.3")
    parser.add_argument("--ffmpeg", default=shutil.which("ffmpeg"))
    args = parser.parse_args()

    masks = [tuple(map(float, m.split(","))) for m in args.mask]
    folder = LOG / args.entry / "photos"
    folder.mkdir(parents=True, exist_ok=True)
    for source in args.files:
        is_clip = source.suffix.lower() in CLIPS
        target = folder / f"{source.stem}{'.mp4' if is_clip else '.jpg'}"
        if is_clip:
            if not args.ffmpeg:
                parser.error("clips need ffmpeg on PATH or --ffmpeg")
            clip(source, target, args.crop, args.ffmpeg)
        else:
            photo(source, target, masks)
        print(target.relative_to(LOG), f"{target.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
