"""Rebuild FriendEdited.stl from OpenSCAD, retaining the original layout triangles."""

import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parent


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
            return count, data[84:]
    raise ValueError(f"Expected a complete binary STL in {path}")


def main():
    target = ROOT / "FriendEdited.stl"
    with tempfile.TemporaryDirectory(dir=ROOT, prefix=".friend-export-") as work:
        stem = Path(work) / "stem.stl"
        subprocess.run(
            [openscad_binary(), "--export-format", "binstl", "-D", 'output="Stem only"',
             "-o", str(stem), str(ROOT / "FriendEdited.scad")],
            check=True,
        )
        # The 18 other parts are already in world coordinates and need no booleans.
        fixed_count, fixed = binary_triangles(ROOT / "source/other-parts.stl")
        stem_count, marked = binary_triangles(stem)
        # OpenSCAD can emit the same facets in a different order between renders.
        ordered_stem = b"".join(sorted(marked[i:i + 50] for i in range(0, len(marked), 50)))
        result = Path(work) / target.name
        header = b"FriendEdited: original layout with parametrically marked stem".ljust(80, b"\0")
        result.write_bytes(header + struct.pack("<I", fixed_count + stem_count) + fixed + ordered_stem)
        result.replace(target)
    print(f"Wrote {target.name} with {fixed_count + stem_count:,} triangles.")


if __name__ == "__main__":
    main()
