"""Build the offline Blue .3 latch viewer from the CAD and motion check outputs.

After rebuilding the latch CAD and checking the motion, run from the checkout:
    python3 -m design.products.blockdiamond.compact.click_viewer.build_view
"""

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[4] / "build/blockdiamond/click/viewer"


def build():
    """Bundle the meshes, trajectory, interface and software renderer in one file."""
    data = json.loads((OUT / "model.json").read_text())
    motion = json.loads((OUT / "trajectory.json").read_text())
    for key in ("spring", "sectionSpring"):
        raised = data[key + "Up"]
        assert data[key]["f"] == raised["f"]
        assert len(data[key]["v"]) == len(raised["v"])
        del raised["f"]
    for step in ("insert", "release"):
        points = motion[step]
        assert len(points) > 1 and max(p[1] for p in points) > 0
    script = (
        (HERE / "latch.js")
        .read_text()
        .replace("/*RENDER*/", (HERE / "cpu.js").read_text())
    )
    page = (
        (HERE / "latch.html.in")
        .read_text()
        .replace("/*ENGINE*/", script)
        .replace("__MODEL__", json.dumps(data, separators=(",", ":")))
        .replace("__TRAJECTORY__", json.dumps(motion, separators=(",", ":")))
    )
    dest = OUT / "Blue-03-latch.html"
    dest.write_text(page)
    print(dest, dest.stat().st_size)


if __name__ == "__main__":
    build()
