"""Package bed-oriented Red Oxide STLs and slice all three plates locally.

From the repository root, with the cam dependencies installed and Bambu Studio
on macOS, build a project and optionally slice it into a separate directory::

    python -m cams.Toytem.src.oxide_project "Red Oxide.3mf" \
        "01 Graphite.stl" "02 White.stl" "03 Red.stl" --slice-dir /tmp/oxide-slices

To slice an existing project, omit all three STL paths. No printer is contacted.
"""

import argparse
import json
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile

import numpy as np
import trimesh

from cams.Toytem.src import bambu_project as bp

STUDIO = Path("/Applications/BambuStudio.app/Contents/MacOS/BambuStudio")
PRINTER = "Bambu Lab A1 0.4 nozzle"
PROCESS = "0.20mm Standard @BBL A1"
FILAMENT = "Generic PETG @BBL A1"
PLATES = ("01 Graphite", "02 White", "03 Red")
COLORS = ("#2E353D", "#F7F7F2", "#D92E34")
OBJECTS = "Metadata/model_settings.config"
UPRIGHT = {"One-piece stem", "Thumb saddle"}


def _studio(directory, *args):
    # Studio writes result.json to its working directory even for configuration
    # exports. Run in a scratch or output directory, never in the source tree.
    result = subprocess.run(
        [str(STUDIO), *map(str, args)],
        check=False,
        cwd=directory,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    path = directory / "result.json"
    report = json.loads(path.read_text()) if path.is_file() else {}
    if result.returncode or report.get("return_code") != 0:
        raise RuntimeError(
            f"Bambu Studio failed ({result.returncode}): "
            f"{report.get('error_string', 'missing result.json')}\n{result.stdout[-2000:]}"
        )
    return report


def _preset(kind, name):
    """Resolve Studio's packaged profile inheritance, including machine G-code."""
    root = STUDIO.parents[1] / "Resources/profiles/BBL" / kind
    settings = json.loads((root / f"{name}.json").read_text())
    parent = settings.pop("inherits", None)
    flat = _preset(kind, parent) if parent else {}
    for extra in settings.pop("include", []):
        flat.update(_preset(kind, extra))
    return flat | settings


def _settings(directory, colors):
    # Export the actual A1 schema and defaults with Studio. No machine G-code
    # or other printer-specific settings from the shared P1S template survive.
    machine = _preset("machine", PRINTER)
    process = _preset("process", PROCESS)
    filament = _preset("filament", FILAMENT)
    if any(PRINTER not in p["compatible_printers"] for p in (process, filament)):
        raise ValueError(
            "Studio's PETG or 0.20 mm profile is incompatible with the A1."
        )
    overrides = {
        "brim_type": "no_brim",
        "elefant_foot_compensation": "0.15",
        "enable_prime_tower": "0",
        "enable_support": "0",
        "initial_layer_print_height": "0.2",
        "layer_height": "0.2",
        "sparse_infill_density": "15%",
        "support_type": "tree(auto)",
        "wall_generator": "arachne",
        "wall_loops": "3",
    }
    process.update(overrides, curr_bed_type="Textured PEI Plate")
    (directory / "machine.json").write_text(json.dumps(machine))
    (directory / "process.json").write_text(json.dumps(process))
    files = []
    for i, color in enumerate(colors):
        preset = dict(
            filament, default_filament_colour=[color], filament_colour=[color]
        )
        files.append(f"filament{i}.json")
        (directory / files[-1]).write_text(json.dumps(preset))
    _studio(
        directory,
        "--load-settings",
        "process.json;machine.json",
        "--load-filaments",
        ";".join(files),
        "--export-settings",
        "a1.json",
    )
    config = json.loads((directory / "a1.json").read_text())
    if (
        config["printer_settings_id"] != PRINTER
        or config["print_settings_id"] != PROCESS
        or config["filament_settings_id"] != [FILAMENT] * 3
        or config["filament_type"] != ["PETG"] * 3
        or config["filament_colour"] != list(colors)
        or config["nozzle_diameter"] != ["0.4"]
        or any(config[k] != value for k, value in overrides.items())
    ):
        raise ValueError("Unexpected Studio profile after A1 preset export.")
    config.update(
        extruder_colour=[colors[0]],
        wipe_tower_x=["15"] * 3,
        wipe_tower_y=["220"] * 3,
        different_settings_to_system=[";".join(sorted(overrides)), "", "", "", ""],
    )
    return config


def _bodies(path, title, labels):
    # Sort by first face in the source file, even when a graph backend changes
    # the order of its connected components. Keep XY and the bed-facing side.
    mesh = trimesh.load_mesh(path)
    groups = trimesh.graph.connected_components(
        mesh.face_adjacency, nodes=np.arange(len(mesh.faces)), engine="scipy"
    )
    shells = mesh.submesh(sorted(groups, key=np.min), repair=False)
    if labels is None:
        labels = [f"{title[3:]} {i + 1:02}" for i in range(len(shells))]
    if not len(shells) or len(labels) != len(shells):
        raise ValueError(f"{path}: found {len(shells)} bodies for {len(labels)} labels")
    for label, body in zip(labels, shells, strict=True):
        lo, hi = body.bounds
        if (
            not body.is_volume
            or abs(lo[2]) > 0.001
            or min(lo) < -0.001
            or max(hi) > 256.001
        ):
            raise ValueError(
                f"{path}: invalid solid or bed placement for {label}: {body.bounds}"
            )
    return list(zip(labels, shells, strict=True))


def write_project(destination, stls, names=None, *, supported=None, colors=COLORS):
    """Build the A1 project. Supply STLs and optional lists of labels in plate order.

    Labels follow the first triangle of each solid in its STL. Unlabelled inputs
    must follow the kit export order. Only the uprights and triggers get trees.
    White and Red remain support-free. A single STL builds the thumb sample.
    """
    destination = Path(destination)
    trial = len(stls) == 1
    titles = ("Thumb fit check",) if trial else PLATES
    if names is None:
        # Preserve per-object settings when repacking the kit from the CLI.
        from .oxide.plates import LAYOUT

        names = [list(LAYOUT[0])[:3]] if trial else [list(group) for group in LAYOUT]
    plates = [
        (title, color, _bodies(path, title, labels))
        for title, color, path, labels in zip(
            titles, colors[: len(titles)], stls, names, strict=True
        )
    ]
    graphite = {label for label, _ in plates[0][2]}
    supported = graphite - {"Snap clip"} if supported is None else set(supported)
    if supported - graphite:
        raise ValueError(f"Unknown Graphite labels: {sorted(supported - graphite)}")
    with TemporaryDirectory(prefix="toytem-oxide-") as tmp:
        directory = Path(tmp)
        config = _settings(directory, colors)
        template = directory / "plates.3mf"
        title = "Toytem #2 Red Oxide" + (" thumb sample" if trial else "")
        bp.write_project(template, plates, project_title=title)
        with ZipFile(template) as archive:
            settings = ET.fromstring(archive.read(OBJECTS))
            for obj in settings.findall("object"):
                meta = {e.get("key"): e.get("value") for e in obj.findall("metadata")}
                if meta["extruder"] == "1" and meta["name"] in supported:
                    # Per-object overrides are retained in Studio project round trips.
                    bp._metadata(obj, enable_support="1", support_type="tree(auto)")
                if meta["name"] in UPRIGHT:
                    # Limit trees under the loop to its first shoulders so no
                    # branch grows into a T socket or the cross passage. Only
                    # the full stem needs regular trees under both band posts.
                    if trial or meta["name"] == "Thumb saddle":
                        bp._metadata(obj, support_critical_regions_only="1")
                    bp._metadata(
                        obj,
                        brim_type="outer_only",
                        brim_width="6",
                        brim_object_gap="0.1",
                        support_on_build_plate_only="1",
                    )
                elif meta["name"] == "Front axle sleeve":
                    bp._metadata(
                        obj,
                        brim_type="outer_only",
                        brim_width="3.5",
                        brim_object_gap="0.1",
                    )
            replacements = {
                bp.SETTINGS: json.dumps(config, sort_keys=True, ensure_ascii=False),
                OBJECTS: ET.tostring(settings, encoding="utf-8", xml_declaration=True),
            }
            destination.parent.mkdir(parents=True, exist_ok=True)
            with ZipFile(destination, "w") as output:
                for entry in archive.infolist():
                    data = replacements.get(entry.filename)
                    output.writestr(
                        entry,
                        archive.read(entry) if data is None else data,
                        compress_type=ZIP_DEFLATED,
                    )
    return destination


def slice_project(project, output_dir):
    """Slice all plates without reorientation or rearrangement and return Studio's report."""
    directory = Path(output_dir).resolve()
    directory.mkdir(parents=True, exist_ok=True)
    report = _studio(
        directory,
        "--arrange",
        0,
        "--orient",
        0,
        "--slice",
        0,
        "--export-3mf",
        "sliced.gcode.3mf",
        "--outputdir",
        directory,
        Path(project).resolve(),
    )
    if [plate["id"] for plate in report["sliced_plates"]] not in ([1], [1, 2, 3]):
        raise RuntimeError("Expected the thumb sample or three sliced plates.")
    for plate in report["sliced_plates"]:
        if plate["filament_change_times"] or [f["id"] for f in plate["filaments"]] != [
            plate["id"]
        ]:
            raise RuntimeError(
                f"Unexpected filament assignment on plate {plate['id']}."
            )
        if plate["id"] > 1 and plate["feature_type_times"].get("Support", 0):
            raise RuntimeError(f"Unexpected support on plate {plate['id']}.")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("stls", type=Path, nargs="*")
    parser.add_argument("--slice-dir", type=Path)
    args = parser.parse_args()
    if args.stls:
        if len(args.stls) not in (1, 3):
            parser.error(
                "Supply the thumb sample STL, or Graphite, White and Red in that order."
            )
        write_project(args.project, args.stls)
    elif not args.slice_dir:
        parser.error(
            "Supply three STLs or use --slice-dir to slice an existing project."
        )
    if args.slice_dir:
        print(json.dumps(slice_project(args.project, args.slice_dir), indent=2))


if __name__ == "__main__":
    main()
