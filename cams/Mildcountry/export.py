"""Export complete toy cams, common and size-specific parts, and replacement sets."""

import argparse
import os
import shutil
import struct
import subprocess
import tempfile
from pathlib import Path

if __package__:
    from .alpine import build_alpine
else:
    from alpine import build_alpine


ROOT = Path(__file__).resolve().parent
DESIGNS = ROOT / "src"
PRINTS = ROOT / "prints"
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
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(header + struct.pack("<I", len(triangles) // 50) + triangles)
    return path


def build(size, executable, common, work):
    name = f"Cam #{size}"
    source = DESIGNS / f"{name}.scad"
    stem = render(executable, source, "Stem only", work / f"stem-{size}.stl")
    lobes = render(executable, source, "Lobes only", work / f"lobes-{size}.stl")
    if size == 3:
        links = binary_triangles(DESIGNS / "source/original-brackets.stl")
    else:
        links = render(executable, source, "Trigger links only", work / f"links-{size}.stl")
    unique = lobes + links + stem
    return [
        write_stl(work / "split" / f"{name} unique.stl",
                  f"{name}: four lobes, two links and engraved stem", unique),
        write_stl(work / "complete" / f"{name}.stl",
                  f"{name} toy: common hardware, four lobes, engraved stem", common + unique),
        write_stl(work / "replacements" / f"{name} lobes.stl",
                  f"{name}: four grooved lobes", lobes),
        write_stl(work / "replacements" / f"{name} stem.stl",
                  f"{name}: rounded engraved stem", stem),
        write_stl(work / "replacements" / f"{name} links.stl",
                  f"{name}: two trigger links", links),
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sizes", type=int, nargs="*", metavar="SIZE",
                        help="1, 2 or 3. With no arguments, rebuild all sizes.")
    args = parser.parse_args()
    if any(size not in SIZES for size in args.sizes):
        parser.error("Choose toy cam sizes 1, 2 or 3.")
    sizes = list(dict.fromkeys(args.sizes)) or SIZES
    executable = openscad_binary()
    stock_pins = binary_triangles(DESIGNS / "source/stock-pins.stl")
    # A failed render leaves every existing output in place.
    with tempfile.TemporaryDirectory(dir=ROOT, prefix=".cam-export-") as folder:
        work = Path(folder)
        source = DESIGNS / f"Cam #{sizes[0]}.scad"
        common = stock_pins + render(executable, source, "Kit hardware", work / "kit.stl")
        housing = render(executable, source, "Trigger housing", work / "housing.stl")
        outputs = [
            write_stl(work / "split" / "Common.stl",
                      "Shared cam hardware: sleeve, guide, pins and caps", common),
            write_stl(work / "replacements" / "Trigger housing.stl",
                      "Alpine trigger housing: paired fins for full-width Pin 5", housing),
        ]
        for pin, contents in [(3, "guide shaft and end button"), (5, "two pins and two caps")]:
            name = f"Pin {pin}"
            replacement = render(executable, source, f"{name} set", work / f"{name}.stl")
            outputs.append(write_stl(work / "replacements" / f"{name}.stl",
                                     f"{name}: {contents}", replacement))
        for size in sizes:
            outputs.extend(build(size, executable, common, work))
        outputs.extend(build_alpine(work, binary_triangles, write_stl, stock_pins, sizes))
        for path in outputs:
            destination = PRINTS / path.relative_to(work)
            destination.parent.mkdir(parents=True, exist_ok=True)
            path.replace(destination)
            print(f"Wrote {destination.relative_to(ROOT)}.")


if __name__ == "__main__":
    main()
