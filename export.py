"""Build the selected toy cams and the shared Pin 5 replacement set."""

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


def write_stl(path, description, triangles):
    header = description.encode("ascii").ljust(80, b"\0")
    path.write_bytes(header + struct.pack("<I", len(triangles) // 50) + triangles)
    return path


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
    return write_stl(work / f"{name}.stl",
                     f"{name} toy: common hardware, four lobes, engraved stem", triangles)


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
        source = ROOT / f"Cam #{sizes[0]}.scad"
        common += render(executable, source, "Kit pin positions", work / "kit-pins.stl")
        replacement = render(executable, source, "Pin 5 set", work / "replacement.stl")
        outputs = [write_stl(work / "Pin 5.stl", "Pin 5: two pins and two caps", replacement)]
        outputs.extend(build(size, executable, common, work) for size in sizes)
        for path in outputs:
            path.replace(ROOT / path.name)
            print(f"Wrote {path.name}.")


if __name__ == "__main__":
    main()
