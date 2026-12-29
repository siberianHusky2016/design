"""Standalone thumb joint and fit sample projects for the Bambu A1."""

import argparse
import json
import shutil
import tempfile
from dataclasses import dataclass
from hashlib import sha256
from itertools import combinations
from pathlib import Path
from xml.etree import ElementTree as ET

import numpy as np
import trimesh as tm

from design.components.printing import bambu as bp
from design.components.printing.profiles import a1_petg

from .. import plates as base
from . import direct_lock as lock
from . import one_plate_checks as checks


@dataclass(frozen=True)
class LockVariant:
    """Keep matching meshes and print settings together across the A1 projects."""

    root: Path
    name: str
    rail: str
    loop: str
    socket_layer: str = "0.12"
    socket_angle: str = "0"
    wedge: str | None = None

    @property
    def replacements(self):
        """A wedge can occupy the old spring position in the full kit."""
        result = {1: self.rail, 2: self.loop}
        if self.wedge:
            result[20] = self.wedge
        return result

    def layout(self, sample):
        socket, rail = (22, 23) if sample else (2, 1)
        if self.wedge:
            return [(socket, 52, 166), (26, 90, 26), (rail, 195, 128)]
        return [(socket, 70, 128), (rail, 195, 128)]


DIRECT = LockVariant(lock.OUT, "Direct", "01_lock_rail", "02_lock_loop")


def build(sample, variant=DIRECT):
    upgrade = "upgrade" if variant.wedge else "pair"
    title = (
        f"B4-{variant.name}-lock-fit-A1"
        if sample
        else f"B4-Blue-03-{variant.name}-lock-{upgrade}-A1"
    )
    # Supply the short coupon in one color. For the working parts keep
    # the loop black and the rail white. The tall rail always finishes last.
    slot_colors = ["#252932"] if sample else ["#252932", "#E9EDF3"]
    cfg = base.settings(base.Plate(title, "black", (), 0.2, 3, slow=True))
    if not sample:
        standard = a1_petg()
        for k, v in standard.items():
            if isinstance(v, list) and len(v) != len(cfg[k]):
                cfg[k] = v
        cfg["flush_volumes_matrix"] = ["0", "576", "121", "0"]
        cfg["filament_colour"] = cfg["default_filament_colour"] = slot_colors
        cfg["extruder_colour"] = slot_colors[:1]
    cfg.update(print_sequence="by object", flush_into_support="0")
    bodies = []
    for n, cx, cy in variant.layout(sample):
        (path,) = (variant.root / "stl").glob(f"{n:02}_*.stl")
        m = tm.load_mesh(path)
        assert m.is_volume and m.is_watertight and m.body_count == 1
        m.apply_translation(
            np.r_[cx, cy, 0] - np.r_[m.bounds.mean(axis=0)[:2], m.bounds[0, 2]]
        )
        bodies.append((path.stem[:-3], m))
    files = bp.project_files([(title, slot_colors[0], bodies)], title, profile=cfg)
    C = bp.CORE
    ET.register_namespace("", C[1:-1])
    root = ET.fromstring(files[bp.MODEL])
    root.set("xmlns:BambuStudio", "http://schemas.bambulab.com/package/2021")
    materials = root.find(C + "resources/" + C + "basematerials")
    if not sample:
        ET.SubElement(
            materials,
            C + "base",
            name="White PETG",
            displaycolor=slot_colors[-1] + "FF",
        )
    root.find(
        f"{C}metadata[@name='Description']"
    ).text = "Keep the saved sequence. Loop first, rail last. Use one #6-32 x 3/8 in round-head screw and nut. Tabletop toy only."
    objects = {x.get("id"): x for x in root.find(C + "resources").findall(C + "object")}
    meta = ET.fromstring(files[bp.MODEL_SETTINGS])
    for i, obj in enumerate(meta.findall("object")):
        rail = i == len(bodies) - 1
        wedge = bodies[i][0].startswith("26_")
        slot = 2 if rail and not sample else 1
        part = obj.find("part")
        for e in (obj, part):
            bp.set_value(e, "extruder", slot)
        objects[part.get("id")].set("pindex", str(slot - 1))
        bp.metadata(
            obj,
            layer_height="0.2" if rail else variant.socket_layer,
            brim_width="6" if rail and not sample else "3",
            brim_object_gap="0" if rail else "0.10",
            sparse_infill_density="15%" if rail else "100%" if wedge else "35%",
            bridge_angle=variant.socket_angle if i == 0 else "0",
        )
        if wedge:
            bp.set_value(obj, "sparse_infill_pattern", "rectilinear")
    files[bp.MODEL] = ET.tostring(root, encoding="utf-8", xml_declaration=True)
    files[bp.MODEL_SETTINGS] = ET.tostring(meta, encoding="utf-8", xml_declaration=True)
    project = variant.root / (title + ".3mf")
    bp.archive(project, files)
    imported = checks._read(project)
    for name, m in bodies:
        assert np.allclose(
            m.vertices, imported[name].mesh.vertices, rtol=0, atol=0.00001
        )
        assert np.array_equal(m.faces, imported[name].mesh.faces)
    return project


def run(sample, env, keep, variant=DIRECT):
    name = "sample" if sample else "pair"
    p = build(sample, variant)
    job = {"file": p.name, "sha256": sha256(p.read_bytes()).hexdigest()}
    if env:
        with tempfile.TemporaryDirectory() as temp:
            d = Path(temp)
            stats = base.invoke(p, d, env)
            assert (
                stats["filament_change_times"] == int(not sample)
                and not stats["warning_message"]
            )
            layout = variant.layout(sample)
            assert [int(o["name"][:2]) for o in stats["objects"]] == [
                n for n, x, y in layout
            ]
            cfg = json.loads((d / "effective.json").read_text())
            assert (
                cfg["print_sequence"] == "by object"
                and cfg["enable_prime_tower"] == "0"
                and cfg["printer_model"] == "Bambu Lab A1"
                and cfg["nozzle_diameter"] == ["0.4"]
                and cfg["curr_bed_type"] == "Textured PEI Plate"
            )
            rows = list(base.paths(d / "plate_1.gcode"))
            assert not any(s[1].startswith("Support") for s in rows)
            assert all(
                o["bbox"]["height"] < float(cfg["extruder_clearance_height_to_rod"])
                for o in stats["objects"][:-1]
            )
            centers = np.asarray([(x, y) for n, x, y in layout])
            starts = np.asarray([s[3] for s in rows])
            nearest = np.argmin(((starts[:, None] - centers) ** 2).sum(axis=2), axis=1)
            hulls = [
                checks._hull([rows[j] for j in np.flatnonzero(nearest == i)])
                for i in range(len(layout))
            ]
            for i, (n, _, _) in enumerate(layout):
                heights = np.unique([rows[j][0] for j in np.flatnonzero(nearest == i)])
                step = 0.2 if n in (1, 23) else float(variant.socket_layer)
                assert np.isclose(heights[0], 0.2)
                assert np.isclose(np.median(np.diff(heights)), step)
                assert (
                    abs(heights[-1] - stats["objects"][i]["bbox"]["height"])
                    <= step / 2 + 0.001
                )
            gap = min(a.distance(b) for a, b in combinations(hulls, 2))
            assert gap > float(cfg["extruder_clearance_max_radius"])
            job.update(
                seconds=stats["total_predication"],
                grams=sum(f["total_used_g"] for f in stats["filaments"]),
                changes=stats["filament_change_times"],
                hull_clearance_mm=round(gap, 3),
                flush_g=sum(
                    f["total_used_g"] - f["main_used_g"] for f in stats["filaments"]
                ),
            )
            if keep:
                dest = keep / name
                dest.mkdir(parents=True, exist_ok=True)
                for f in ["effective.json", "result.json", "plate_1.gcode"]:
                    shutil.copyfile(d / f, dest / f)
    (variant.root / "checks").mkdir(exist_ok=True)
    (variant.root / "checks" / f"{name}.json").write_text(
        json.dumps(job, indent=2) + "\n"
    )
    print(job, flush=True)


def main(variant=DIRECT):
    ap = argparse.ArgumentParser()
    ap.add_argument("--slice-env", type=Path)
    ap.add_argument("--keep", type=Path)
    args = ap.parse_args()
    for sample in (True, False):
        run(
            sample,
            args.slice_env.resolve() if args.slice_env else None,
            args.keep,
            variant,
        )


if __name__ == "__main__":
    main()
