"""Compare the packaged B4 Study 12 open pose with the fixed Z4 reconstruction."""

import base64
import hashlib
import json
from pathlib import Path

from references.cams.BlackDiamond.compare import BUILD, HERE, REFERENCE, VENDOR, pack

SOURCE = Path(__file__).resolve().parent
OUT = BUILD / "study12"


def write():
    catalog = json.loads((HERE.parent / "commercial.json").read_text())["z4"]
    assert HERE.parent / catalog["asset"] == REFERENCE
    assert hashlib.sha256(REFERENCE.read_bytes()).hexdigest() == catalog["sha256"]
    meta = json.loads((HERE / "dimensions.json").read_text())
    product, macro = [
        base64.b64encode((HERE / record["local"]).read_bytes()).decode()
        for record in meta["visualSources"][:2]
    ]
    page = (SOURCE / "compare.html.in").read_text()
    for tag, content in {
        "LICENSE": (VENDOR / "three.LICENSE").read_text(),
        "THREE": (VENDOR / "three.min.js").read_text(),
        "PRODUCT": product,
        "MACRO": macro,
        "REFERENCE": pack(REFERENCE),
        "DESIGN": pack(OUT / "open.glb"),
        "VIEWER": (SOURCE / "compare.js").read_text(),
    }.items():
        marker = "{{" + tag + "}}"
        assert page.count(marker) == 1
        page = page.replace(marker, content)
    dest = OUT / "Blue-03-vs-Z4.html"
    dest.write_text(page)
    print(f"{dest} ({dest.stat().st_size / 2**20:.1f} MiB)")


if __name__ == "__main__":
    write()
