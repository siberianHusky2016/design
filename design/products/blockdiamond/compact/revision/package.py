"""Package the editable, checked Blue .3 kit without machine-specific G-code."""

import json
import re
from hashlib import sha256
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from .model import OUT


def run():
    jobs = json.loads((OUT / "jobs.json").read_text())
    parts = json.loads((OUT / "parts.json").read_text())
    kit = OUT / "B4-Blue-03-Study-12.zip"
    files = {}
    for name, job in jobs.items():
        folder = OUT / "slices" / name
        assert job == json.loads((folder / "job.json").read_text())
        assert (
            sha256((folder / "plate_1.gcode").read_bytes()).hexdigest()
            == job["gcode_sha256"]
        )
        path = OUT / "plates" / job["file"]
        assert sha256(path.read_bytes()).hexdigest() == job["sha256"]
        with ZipFile(path) as z:
            assert z.testzip() is None and not any(
                "gcode" in n.lower() for n in z.namelist()
            )
        dest = "Optional-fit" if name == "fit" else "A1"
        files[f"{dest}/{path.name}"] = path
        for row in job["objects"]:
            stl = OUT / "stl" / row["stl"]
            assert sha256(stl.read_bytes()).hexdigest() == row["source_sha256"]
            files[f"STL/{stl.name}"] = stl
    assert sum(p["qty"] for p in parts.values() if not p["sample"]) == 14
    assert {k[4:] for k in files if k.startswith("STL/")} == parts.keys()
    # This single-part option is for an unglued Study 12 frame. It does
    # not replace the matched guide, trigger and cover in the main kit.
    upgrade = json.loads((OUT / "upgrade/job.json").read_text())
    loop = OUT / "upgrade" / upgrade["file"]
    assert sha256(loop.read_bytes()).hexdigest() == upgrade["sha256"]
    (sample,) = upgrade["objects"]
    assert (
        sample["source_sha256"]
        == sha256((OUT / "stl" / sample["stl"]).read_bytes()).hexdigest()
    )
    assert (
        json.loads((OUT / "stop-checks.json").read_text())["toolpaths"][
            "grip_gcode_sha256"
        ]
        == jobs["grip"]["gcode_sha256"]
    )
    files[f"Optional-loop/{loop.name}"] = loop
    files["Study-12-details.png"] = OUT / "art" / "Study-12-details.png"
    files["Checks/loop-only.json"] = OUT / "upgrade/job.json"
    for k in ["Blue-03.html", "Blue-03-bench.pdf", "open.glb", "closed.glb"]:
        files[k] = OUT / k
    for k in [
        "jobs",
        "parts",
        "head-checks",
        "body-checks",
        "head-paths",
        "protector-checks",
        "stop-checks",
    ]:
        files[f"Checks/{k}.json"] = OUT / (k + ".json")
    # Make the guide portable without requiring a checkout or build tree.
    text = Path(__file__).with_name("README.md").read_text().split("## Rebuild")[0]
    text = re.sub(
        r"^\[Print report.*$",
        "Open Blue-03.html for the 3D comparison. Print Blue-03-bench.pdf at 100% scale.",
        text,
        flags=re.MULTILINE,
    )
    text = text.replace("The print links refer to local build outputs. ", "")
    text = re.sub(r"!\[.*?\]\(.*?\)", "", text)
    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"\1", text)
    text = text.replace(
        "## Print sequence",
        "## Print sequence\n\nUse the four projects in A1 for one cam. The two pieces in Optional-fit are samples. The STL files are alternatives to the projects.",
    )
    with ZipFile(kit, "w", compression=ZIP_DEFLATED, compresslevel=6) as z:
        z.writestr("Read-me.md", text.strip() + "\n")
        for name, path in files.items():
            z.write(path, name)
    with ZipFile(kit) as z:
        assert z.testzip() is None
        for name, path in files.items():
            assert z.read(name) == path.read_bytes()
    print(kit, len(files) + 1, kit.stat().st_size)


if __name__ == "__main__":
    run()
