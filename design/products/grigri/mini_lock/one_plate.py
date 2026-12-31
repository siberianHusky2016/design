"""One sequential A1 plate for the sliding-lock Mini. Positions in bed mm."""

from pathlib import Path
from xml.etree import ElementTree as ET

import numpy as np

from design.components.printing import bambu as bp
from design.core.geometry import mesh, mesh_of

from .. import mini
from .. import printing as common
from . import model as lock
from .printing import PLA, settings

OUTPUT = Path("build/grigri/mini-lock-one")
NAME = "GRIGRI-Mini-Orange-Lock-One-Plate-A1"
COLORS = [lock.WHITE, lock.ORANGE, lock.BLACK]
CENTERS = [(174, 222), (70, 52)]


def profile():
    cfg = common.profile(COLORS, 1)
    for key, (value,) in PLA.items():
        cfg[key][:2] = [value, value]
    rear = settings(False)
    # Only the PETG object can generate supports. Purge to the chute before
    # starting the second material to keep PLA out of the studs and supports.
    changes = {
        k: v
        for k, v in rear.items()
        if k.startswith("support_")
        or k
        in (
            "top_shell_layers",
            "bottom_shell_layers",
            "top_surface_speed",
            "top_surface_pattern",
            "bridge_speed",
            "sparse_infill_density",
        )
    }
    changes.update(
        print_sequence="by object",
        enable_prime_tower="0",
        enable_support="0",
        support_filament="0",
        support_interface_filament="0",
        flush_into_support="0",
        flush_into_objects="0",
        flush_into_infill="0",
        bridge_angle="180",
        first_layer_print_sequence=["1", "2", "3"],
    )
    cfg.update(changes)
    cfg.update(
        default_filament_profile=cfg["filament_settings_id"].copy(),
        textured_plate_temp=["65"] * 3,
        textured_plate_temp_initial_layer=["65"] * 3,
        flush_volumes_matrix=["0", "272", "800", "570", "0", "800", "800", "800", "0"],
    )
    overrides = cfg["different_settings_to_system"]
    overrides[0] = ";".join(sorted(set(overrides[0].split(";")) | changes.keys()))
    return cfg


def parts(white_rivets=False):
    black, white, orange = lock.halves()
    original = white + orange
    if not white_rivets:
        # Put the color change on one horizontal plane. The raised pivot
        # heads and the small relief at the heel now print with the face.
        white, orange = original.split_by_plane((0, 0, -1), -mini.SCALE_SEAT)
        assert (white ^ orange).volume() < 1e-6
        joint = white + orange
        assert (original - joint).volume() + (joint - original).volume() < 1e-5
        np.testing.assert_allclose(
            white.bounding_box()[5], orange.bounding_box()[2], atol=1e-5
        )
    return [
        (1, "White PLA core and catch", mesh(white)),
        (2, "Orange PLA face", mesh(orange)),
        (3, "Black PETG back and studs", mesh_of(black)),
    ]


def write(path, *, white_rivets=False):
    pieces = parts(white_rivets)
    cfg = profile()
    files = bp.project_files(
        [("GRIGRI Mini", COLORS[0], [(n, t) for _, n, t in pieces])], NAME, profile=cfg
    )
    ns = bp.CORE
    ET.register_namespace("", ns[1:-1])
    root = ET.fromstring(files[bp.MODEL])
    root.set("xmlns:BambuStudio", "http://schemas.bambulab.com/package/2021")
    root.find(
        ns + "metadata[@name='Description']"
    ).text = "One locking Mini. Print the two-color PLA front before the PETG back. Keep the saved layout, bed supports under the back and timelapse off. Decoration only."
    resources = root.find(ns + "resources")
    build = root.find(ns + "build")
    build.clear()
    bases = resources.find(ns + "basematerials")
    bases.clear()
    bases.set("id", "1")
    for (_, label, _), color in zip(pieces, COLORS, strict=True):
        ET.SubElement(bases, ns + "base", name=label, displaycolor=color + "FF")
    leaves = {}
    for node in resources.findall(ns + "object"):
        if node.find(ns + "mesh") is None:
            resources.remove(node)
        else:
            leaves[node.get("name")] = node
    conf = ET.Element("config")
    plate = ET.Element("plate")
    bp.metadata(
        plate, plater_id=1, plater_name="GRIGRI Mini - one plate", locked="false"
    )
    for i, (label, vols) in enumerate(
        [("01 PLA front", pieces[:2]), ("02 PETG back", pieces[2:])]
    ):
        k = str(101 + i)
        group = ET.SubElement(resources, ns + "object", id=k, type="model", name=label)
        refs = ET.SubElement(group, ns + "components")
        bounds = np.array([t.bounds for _, _, t in vols])
        low, high = bounds[:, 0].min(0), bounds[:, 1].max(0)
        center = (low + high) / 2
        ET.SubElement(
            build,
            ns + "item",
            objectid=k,
            transform=bp.translation([*CENTERS[i], center[2] - low[2]]),
        )
        record = ET.SubElement(conf, "object", id=k)
        primary = vols[0][0]
        bp.metadata(
            record,
            name=label,
            extruder=primary,
            enable_support=i,
            support_filament=primary,
            support_interface_filament=primary,
            brim_type="no_brim",
        )
        for slot, part, t in vols:
            leaf = leaves[part]
            leaf.set("pindex", str(slot - 1))
            ET.SubElement(
                refs,
                ns + "component",
                objectid=leaf.get("id"),
                transform=bp.translation(t.bounds.mean(0) - center),
            )
            bp.metadata(
                ET.SubElement(record, "part", id=leaf.get("id"), subtype="normal_part"),
                name=part,
                extruder=slot,
            )
        bp.metadata(
            ET.SubElement(plate, "model_instance"),
            object_id=k,
            instance_id=0,
            identify_id=i + 1,
        )
    conf.append(plate)
    for key, node in [(bp.MODEL, root), (bp.MODEL_SETTINGS, conf)]:
        files[key] = ET.tostring(node, encoding="utf-8", xml_declaration=True)
    step = mini.FACE + 0.6 - lock.SEAM
    top = mini.SCALE_RIM - lock.SEAM
    files["Metadata/layer_heights_profile.txt"] = (
        f"object_id=1|0;0.2;{step - 0.001:.3f};0.2;{step:g};0.1;{top:g};0.1\n"
    ).encode()
    bp.archive(path, files)


if __name__ == "__main__":
    from . import viewer

    write(OUTPUT / (NAME + ".3mf"))
    viewer.write(OUTPUT, one_plate=True)
