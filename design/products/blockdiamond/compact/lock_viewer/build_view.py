"""Bundle the direct-lock Blue .3 viewer and the exact joint CAD.

Run after exporting the joint with:
    python3 -m design.products.blockdiamond.compact.lock_viewer.build_view
"""

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[4] / "build/blockdiamond/direct-lock/viewer"


def build():
    """Use the common offline renderer with the direct lock's fixed section planes."""
    data = json.loads((OUT / "model.json").read_text())
    for name in (
        "rail",
        "body",
        "screw",
        "nut",
        "sectionRail",
        "sectionBody",
        "sectionScrew",
        "crossBody",
        "crossRail",
        "crossScrew",
        "crossNut",
    ):
        obj = data[name]
        assert len(obj["v"]) % 3 == 0 and len(obj["f"]) % 3 == 0
        assert 0 <= min(obj["f"]) <= max(obj["f"]) < len(obj["v"]) // 3, name
    params = data["params"]
    assert params["length"] > 2 * params["seat"] + params["nutHeight"]
    assert params["tip"] > params["station"] > params["mouth"]
    script = (
        (HERE / "lock.js")
        .read_text()
        .replace("/*RENDER*/", (HERE.parent / "click_viewer/cpu.js").read_text())
    )
    html = (
        (HERE / "lock.html.in")
        .read_text()
        .replace("/*ENGINE*/", script)
        .replace("__MODEL__", json.dumps(data, separators=(",", ":")))
    )
    dest = OUT / "Blue-03-lock.html"
    dest.write_text(html)
    print(dest, dest.stat().st_size)


if __name__ == "__main__":
    build()
