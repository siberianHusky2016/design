"""Build the selected toy cams, keeping the original shared hardware meshes intact."""

import argparse
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parent
SIZES = (1, 2, 3)


def openscad_binary():
    candidates = [os.environ.get("OPENSCAD"), shutil.which("openscad")]
    apps = sorted(Path("/Applications").glob("OpenSCAD*.app"))
    apps.extend(sorted(Path("/Volumes").glob("OpenSCAD*/OpenSCAD*.app")))
    candidates.extend(app / "Contents/MacOS/OpenSCAD" for app in apps)
    for candidate in candidates:
        if candidate and os.access(candidate, os.X_OK):
            return str(candidate)
    raise SystemExit("Set OPENSCAD to the OpenSCAD executable or add openscad to PATH.")


def binary_triangles(path):
    data = path.read_bytes()
    if len(data) >= 84:
        count = struct.unpack_from("<I", data, 80)[0]
        if count and len(data) == 84 + 50 * count:
            return data[84:]
    raise ValueError(f"Expected a complete binary STL in {path}")


def render(executable, source, part, destination):
    subprocess.run(
        [executable, "--hardwarnings", "--export-format", "binstl",
         "-D", f'output="{part}"', "-o", str(destination), str(source)],
        check=True,
    )
    triangles = binary_triangles(destination)
    # OpenSCAD may emit identical facets in a different order between runs.
    return b"".join(sorted(triangles[i:i + 50] for i in range(0, len(triangles), 50)))


def build(size, executable, common, work):
    name = f"Cam #{size}"
    source = ROOT / f"{name}.scad"
    stem = render(executable, source, "Stem only", work / f"stem-{size}.stl")
    if size == 3:
        head = (binary_triangles(ROOT / "source/original-lobes.stl")
                + binary_triangles(ROOT / "source/original-brackets.stl"))
    else:
        head = render(executable, source, "Head kit only", work / f"head-{size}.stl")
    triangles = common + head + stem
    count = len(triangles) // 50
    header = f"{name} toy: common hardware, four lobes, engraved stem".encode("ascii")
    path = work / f"{name}.stl"
    path.write_bytes(header.ljust(80, b"\0") + struct.pack("<I", count) + triangles)
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sizes", type=int, nargs="*", metavar="SIZE",
                        help="1, 2 or 3. With no arguments, rebuild all sizes.")
    args = parser.parse_args()
    if any(size not in SIZES for size in args.sizes):
        parser.error("Choose toy cam sizes 1, 2 or 3.")
    sizes = list(dict.fromkeys(args.sizes)) or SIZES
    executable = openscad_binary()
    common = binary_triangles(ROOT / "source/common-parts.stl")
    # A failed render leaves every existing output in place.
    with tempfile.TemporaryDirectory(dir=ROOT, prefix=".cam-export-") as folder:
        work = Path(folder)
        outputs = [build(size, executable, common, work) for size in sizes]
        for path in outputs:
            path.replace(ROOT / path.name)
            print(f"Wrote {path.name}.")


if __name__ == "__main__":
    main()
