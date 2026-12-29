"""Package the fixed Z4 and released B4 meshes into an offline inspection view."""

import base64
import gzip
import hashlib
import json
import struct
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
VENDOR = ROOT / "design/core/vendor"
BUILD = ROOT / "build/blockdiamond"
REFERENCE = HERE / "Z4-0.3.glb"


def pack(path):
    """This viewer reads flat GLBs. Fail if a future export differs."""
    raw = path.read_bytes()
    magic, version, size, count, chunk = struct.unpack_from("<4sIII4s", raw)
    assert (magic, version, size, chunk) == (b"glTF", 2, len(raw), b"JSON")
    data = json.loads(raw[20 : 20 + count])
    nodes = [data["nodes"][i] for i in data["scenes"][data["scene"]]["nodes"]]
    for node in nodes:
        assert "mesh" in node and not any(
            key in node for key in ("children", "translation", "rotation", "scale", "matrix")
        ), node["name"]
        for primitive in data["meshes"][node["mesh"]]["primitives"]:
            assert primitive.get("mode", 4) == 4
            assert "indices" in primitive and "POSITION" in primitive["attributes"]
    assert all("byteStride" not in v for v in data["bufferViews"])
    return base64.b64encode(gzip.compress(raw, compresslevel=6, mtime=0)).decode()


def build(
    reference=REFERENCE,
    output=BUILD / "z4/index.html",
    square=BUILD / "square/open.glb",
):
    catalog = json.loads((HERE.parent / "commercial.json").read_text())
    for study in catalog.values():
        if (
            HERE.parent / study["asset"] == reference
            and hashlib.sha256(reference.read_bytes()).hexdigest() != study["sha256"]
        ):
            raise ValueError(f"Review the changed reference and its checksum: {reference}")
    page = (HERE / "compare.html.in").read_text()
    for tag, content in {
        "LICENSE": (VENDOR / "three.LICENSE").read_text(),
        "THREE": (VENDOR / "three.min.js").read_text(),
        "PRODUCT": base64.b64encode((HERE.parent / "photos/Z4-0.3.jpg").read_bytes()).decode(),
        "MACRO": base64.b64encode((HERE.parent / "photos/Z4-0.3-head.webp").read_bytes()).decode(),
        "REFERENCE": pack(reference),
        "DESIGN": pack(BUILD / "bars/open.glb"),
        "SQUARE": pack(square) if square.is_file() else "",
        "VIEWER": (HERE / "compare.js").read_text(),
    }.items():
        marker = "{{" + tag + "}}"
        assert page.count(marker) == 1
        page = page.replace(marker, content)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(page)
    print(f"{output} ({output.stat().st_size / 2**20:.1f} MiB)")


if __name__ == "__main__":
    build()
