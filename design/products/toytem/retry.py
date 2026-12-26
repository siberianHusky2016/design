"""Build the A1 replacement plate with both working springs and the Cam D body.

From the repository root run python -m design.products.toytem.retry.
The gate and spare springs are deliberately excluded.
"""

from pathlib import Path
from xml.etree import ElementTree as ET

import numpy as np

from design.components.hardware import carabiner
from design.components.printing import bambu as bp
from design.components.printing.profiles import a1_petg
from design.products.toytem.interfaces import SIDE
from design.products.toytem.parts.spring import printable
from shared.cams.model import mesh_of

ROOT = Path(__file__).resolve().parents[3]
TITLE = "Toytem Red V4.1 - 2 springs and Cam D"
PROJECT = ROOT / "cams/Toytem/prints/Red-V4.1" / f"{TITLE} - A1.3mf"
COLORS = ["#D92E34", "#141414"]
# Leave the entire right side free for the frame and A1 filament changes.
SPRINGS = ((65, 186), (65, 70))
FRAME = (192, 128)


def profile():
    cfg = a1_petg()
    cfg.update(
        filament_colour=COLORS,
        default_filament_colour=COLORS,
        extruder_colour=COLORS[:1],
        curr_bed_type="Textured PEI Plate",
        # Red to black and black to red from the V4.1 three-color matrix.
        flush_volumes_matrix=["0", "183", "440", "0"],
    )
    options = {
        "print_sequence": "by object",
        "first_layer_print_sequence": ["1", "2"],
        "enable_prime_tower": "0",
        "enable_support": "0",
        "wall_generator": "arachne",
        "wall_loops": "4",
        "elefant_foot_compensation": "0.15",
        "flush_into_support": "0",
        "brim_type": "no_brim",
        "brim_width": "0",
        "sparse_infill_pattern": "gyroid",
        "initial_layer_speed": ["20"],
        "initial_layer_infill_speed": ["30"],
        "initial_layer_travel_acceleration": ["2000"],
        "outer_wall_speed": ["70"],
        "inner_wall_speed": ["110"],
        "sparse_infill_speed": ["100"],
        "internal_solid_infill_speed": ["100"],
        "top_surface_speed": ["70"],
        "default_acceleration": ["3000"],
        "outer_wall_acceleration": ["1500"],
        "travel_acceleration": ["4000"],
        "travel_speed": ["350"],
        "reduce_crossing_wall": "1",
    }
    cfg.update(options)
    mods = cfg["different_settings_to_system"]
    mods[0] = ";".join(sorted(set(mods[0].split(";")).union(options)))
    return cfg


def volumes():
    parts = []
    for i, ((side, name), xy) in enumerate(zip(SIDE, SPRINGS, strict=True), 6):
        # Copy the V4.1 red spring orientation, including the handed key.
        mesh = mesh_of(printable(side).rotate((0, 0, 90)))
        mesh.apply_translation(np.r_[xy - mesh.bounds.mean(0)[:2], -mesh.bounds[0, 2]])
        parts.append((f"{i:02} {name} spring", mesh))
    frame, marks = carabiner.frame(), carabiner.inlay()
    shift = np.r_[FRAME - frame.bounds.mean(0)[:2], -frame.bounds[0, 2]]
    parts.append(("Cam D red body", frame.apply_translation(shift)))
    parts.append(("Black lettering on both faces", marks.apply_translation(shift)))
    for name, mesh in parts:
        assert mesh.is_volume and abs(mesh.bounds[0, 2]) < 1e-5, name
    return parts


def build(destination=PROJECT):
    parts = volumes()
    cfg = profile()
    files = bp.project_files([(TITLE, COLORS[0], parts)], TITLE, profile=cfg)
    c = bp.CORE
    ET.register_namespace("", c[1:-1])
    root = ET.fromstring(files[bp.MODEL])
    root.set("xmlns:BambuStudio", "http://schemas.bambulab.com/package/2021")
    root.find(f"{c}metadata[@name='Description']").text = (
        "06 and 07 in red PETG, then the red Cam D with black inlays. "
        "Keep the saved positions and print by object. Tabletop toy only. "
        "Cam D adapted from Daniel Nilsson, Thingiverse 5334642, CC BY-NC-SA 4.0. "
        "The marks are decorative. Never use for climbing or to support weight."
    )
    res, build = root.find(c + "resources"), root.find(c + "build")
    bases = res.find(c + "basematerials")
    bases[0].set("name", "Red PETG")
    ET.SubElement(bases, c + "base", name="Black PETG", displaycolor=COLORS[1] + "FF")
    settings = ET.fromstring(files[bp.MODEL_SETTINGS])
    plate = settings.find("plate")
    # project_files emits one object per volume. Keep the two inlay faces
    # registered to the frame as a second part of the same physical object.
    front, rear, body, ink = settings.findall("object")
    for obj in (front, rear, body):
        bp.metadata(obj, brim_type="no_brim")
    title = "Cam D"
    bp.set_value(body, "name", title)
    pigment = ink.find("part")
    bp.set_value(pigment, "extruder", 2)
    body.append(pigment)
    settings.remove(ink)
    plate.remove(plate.findall("model_instance")[-1])
    parent = res.find(f"{c}object[@id='{body.get('id')}']")
    parent.set("name", title)
    leaf = res.find(f"{c}object[@id='{pigment.get('id')}']")
    leaf.set("pindex", "1")
    delta = parts[3][1].bounds.mean(0) - parts[2][1].bounds.mean(0)
    ET.SubElement(
        parent.find(c + "components"),
        c + "component",
        objectid=leaf.get("id"),
        transform=bp.translation(delta),
    )
    res.remove(res.find(f"{c}object[@id='{ink.get('id')}']"))
    build.remove(build.find(f"{c}item[@objectid='{ink.get('id')}']"))
    files[bp.MODEL] = ET.tostring(root, encoding="utf-8", xml_declaration=True)
    files[bp.MODEL_SETTINGS] = ET.tostring(
        settings, encoding="utf-8", xml_declaration=True
    )
    bp.archive(destination, files)
    return destination


if __name__ == "__main__":
    print(build())
