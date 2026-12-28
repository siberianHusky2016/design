"""Build one free sleeve and an editable A1 project. No printer connection."""

import argparse
import json
import os
import subprocess
import tempfile
from hashlib import sha256
from pathlib import Path

import trimesh

from design.components.printing.bambu import archive, project_files
from design.components.printing.profiles import a1_petg

from . import bed_mesh
from .checks import estimates

TITLE = "B4 spring sleeve"
PROJECT = "B4 spring A1.3mf"
OUT = Path(__file__).resolve().parents[4] / "build" / "blockdiamond" / "spring"


def project(out):
    """The horizontal flat touches the bed. No attached tabs or spare parts."""
    placed = bed_mesh()
    target = out / "B4 spring.stl"
    placed.export(target)
    check = trimesh.load_mesh(target)
    assert check.is_volume and check.body_count == 1 and check.is_watertight
    placed.apply_translation([128.0, 128.0, 0.0])
    cfg = a1_petg()
    cfg.update(
        curr_bed_type="Textured PEI Plate",
        enable_support="0",
        support_type="tree(auto)",
        brim_type="no_brim",
        brim_width="0",
        enable_prime_tower="0",
        wall_generator="arachne",
        wall_loops="5",
        sparse_infill_density="15%",
        bottom_shell_layers="8",
        top_shell_layers="8",
        sparse_infill_pattern="rectilinear",
        layer_height="0.2",
        initial_layer_print_height="0.2",
        enable_arc_fitting="0",
        print_sequence="by layer",
        filament_colour=["#272D35", "#FFFFFF"],
        extruder_colour=["#272D35"],
        elefant_foot_compensation="0.12",
        initial_layer_speed="20",
        initial_layer_infill_speed=["28"],
        outer_wall_speed=["35"],
        inner_wall_speed=["45"],
        bridge_speed=["20"],
        seam_position="back",
    )
    path = out / PROJECT
    archive(
        path, project_files([(TITLE, "#272D35", [(TITLE, placed)])], TITLE, profile=cfg)
    )
    return path


def trial(path, env_file):
    """Run a slice in an isolated profile. Keep only the trial under build/."""
    dest = path.parent / "slice"
    dest.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest) as home:
        env = os.environ.copy()
        for key, sub in zip(
            ("HOME", "XDG_CONFIG_HOME", "XDG_CACHE_HOME", "XDG_DATA_HOME", "TMPDIR"),
            ("home", "config", "cache", "data", "tmp"),
            strict=True,
        ):
            temp = Path(home) / sub
            temp.mkdir()
            env[key] = str(temp)
        with (dest / "studio.log").open("w") as stream:
            subprocess.run(
                [
                    "bash",
                    "-c",
                    'source "$1"; exec "$BS" --orient 0 --arrange 0 --debug 2 --slice 0 --outputdir "$PWD" --export-settings "$PWD/effective.json" "$2"',
                    "slice-env",
                    str(env_file),
                    str(path),
                ],
                cwd=dest,
                env=env,
                stdout=stream,
                stderr=subprocess.STDOUT,
                timeout=140,
                check=True,
            )
    from .paths import inspect

    return inspect(dest)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--output", type=Path, default=OUT)
    ap.add_argument(
        "--slice-env",
        type=Path,
        help="Shell setup exporting BS and the Bambu Studio runtime paths.",
    )
    arg = ap.parse_args()
    out = arg.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    path = project(out)
    report = estimates()
    report["sha256"] = {
        name: sha256((out / name).read_bytes()).hexdigest()
        for name in [PROJECT, "B4 spring.stl"]
    }
    if arg.slice_env:
        report["slice"] = trial(path, arg.slice_env.resolve())
    (out / "checks.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
