"""Package the editable Study 12 projects without printer-specific G-code."""

import argparse
import json
import re
from collections import Counter
from hashlib import sha256
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from . import model, printing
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


def _contents(folder, expected):
    """Collect only the current manifest. Ignore stale slices after an unsliced build."""
    jobs = json.loads((folder / "jobs.json").read_text())
    parts = json.loads((folder / "parts.json").read_text())
    assert jobs.keys() == expected.keys(), folder
    files = {folder / "jobs.json", folder / "parts.json"}
    counts = Counter()
    sliced = set()
    for name, job in jobs.items():
        project = folder / "plates" / job["file"]
        assert sha256(project.read_bytes()).hexdigest() == job["sha256"], project
        with ZipFile(project) as archive:
            assert archive.testzip() is None and not any(
                "gcode" in n.lower() for n in archive.namelist()
            )
        files.add(project)
        planned = expected[name]
        assert job["color"] == planned.color
        assert job["material"] == ("PLA" if planned.color == "orange" else "PETG")
        assert [int(o["stl"][:2]) for o in job["objects"]] == [
            n for row in planned.rows for n in row
        ]
        for obj in job["objects"]:
            stl = folder / "stl" / obj["stl"]
            assert sha256(stl.read_bytes()).hexdigest() == obj["source_sha256"], stl
            assert parts[stl.name]["color"] == planned.color
            if name != "upgrade":
                counts[stl.name] += 1
            files.add(stl)
        sliced.add("gcode_sha256" in job)
        if "gcode_sha256" in job:
            d = folder / "slices" / name
            assert json.loads((d / "job.json").read_text()) == job
            assert (
                sha256((d / "plate_1.gcode").read_bytes()).hexdigest()
                == job["gcode_sha256"]
            )
    assert counts == Counter({name: part["qty"] for name, part in parts.items()})
    assert len(sliced) == 1
    done = sliced.pop()
    common = "frame" in expected
    assert {int(k[:2]) for k, v in parts.items() if not v["sample"]} == (
        model.SHARED if common else model.SIZED
    )
    assert sum(p["qty"] for p in parts.values() if not p["sample"]) == (
        10 if common else 4
    )
    if not common:
        files.update([folder / "bench.pdf", folder / "kit.json"])
        for pose in ("open.glb", "closed.glb"):
            if (folder / pose).is_file():
                files.add(folder / pose)
    # CAD checks can run without Studio. Exclude stale toolpath results
    # when a later build in the same folder does not request slicing.
    for area in ("head", "body", "protector", "stop"):
        for kind in ("checks", "paths") if done else ("checks",):
            report = folder / f"{area}-{kind}.json"
            if report.is_file():
                files.add(report)
    return files, done


def _start(specs, sliced):
    sizes = ", ".join(s.label + " " + s.size for s in specs)
    state = (
        "The A1 projects passed offline trial slicing. Check your settings and slice again before printing."
        if sliced
        else "UNSLICED. These editable A1 projects still need a slicer check before printing."
    )
    return f"""BlockDiamond B4, Study 12
{sizes}

Tabletop souvenirs only. Never use for climbing or load support.
{state}

Open family.html to inspect the assembly. For one cam, use the bench.pdf and
the four lobes in one size folder. Print Frame, Grip and Guard in shared/plates
once per cam. Together these three projects supply ten shared pieces.

The Fit project tests the joint. The Loop project replaces part 02 alone.
Skip both optional projects for a complete kit. The STL files provide another
way to print the same parts. Read README.md for assembly and hardware.
"""


def run_family(output, specs):
    """Write one shared set per archive. Keep the family viewer's relative paths."""
    output = Path(output)
    specs = list(specs)
    if not specs or len({s.key for s in specs}) != len(specs):
        raise ValueError("Select one or more distinct cam sizes.")
    base, sliced = _contents(output / "shared", printing.SHARED)
    base.update([output / "family.html", output / "README.md"])
    for name in ("family-checks.json", "lineup.png"):
        artifact = output / name
        if artifact.is_file():
            base.add(artifact)
    sizes = {}
    for spec in specs:
        files, checked = _contents(
            output / spec.key, {"lobes": printing.lobe_plate(spec)}
        )
        assert checked == sliced, "Mixed sliced and unsliced Study 12 jobs"
        sizes[spec.key] = files
    archives = {}
    for key, chosen in [("family", specs), *((s.key, [s]) for s in specs)]:
        path = (
            output / "B4-Study-12-Family.zip"
            if key == "family"
            else output / key / f"B4-{printing.size_id(chosen[0])}-Study-12.zip"
        )
        members = sorted(base.union(*(sizes[s.key] for s in chosen)))
        assert all(source.is_file() and source.stat().st_size > 0 for source in members)
        with ZipFile(path, "w", compression=ZIP_DEFLATED, compresslevel=6) as z:
            z.writestr("Start-here.txt", _start(chosen, sliced))
            for source in members:
                z.write(source, source.relative_to(output).as_posix())
        with ZipFile(path) as z:
            assert z.testzip() is None and len(z.namelist()) == len(members) + 1
            for source in members:
                assert (
                    z.read(source.relative_to(output).as_posix()) == source.read_bytes()
                )
        archives[key] = path
        print(path, len(members) + 1, path.stat().st_size)
    return archives


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--family", type=Path, help="Package all sizes from this folder"
    )
    args = parser.parse_args()
    if args.family:
        from .specs import SIZES

        run_family(args.family, SIZES.values())
    else:
        run()
