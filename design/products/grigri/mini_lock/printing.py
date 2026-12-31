"""A1 projects, one bed per material. Run from the repository root."""

from pathlib import Path

import numpy as np

from design.core.geometry import mesh_of
from design.products.blockdiamond.compact.plates import PLA

from .. import mini, rear
from .. import printing as common
from . import model as lock

OUTPUT = Path("build/grigri/mini-lock")
FRONT = "01-Orange-White-PLA-A1"
BACK = "02-Black-PETG-A1"


def settings(front):
    colors = [lock.WHITE, lock.ORANGE] if front else [lock.BLACK]
    cfg = common.profile(colors, 1, multicolor=front)
    # Reduce the common three-filament preset to the exact spools on this bed.
    count = len(colors)
    for key, value in list(cfg.items()):
        if isinstance(value, list) and len(value) == 3:
            cfg[key] = value[:count]
    for key in ("inherits_group", "different_settings_to_system"):
        cfg[key] = cfg[key][: count + 1] + cfg[key][-1:]
    cfg.update(
        top_shell_layers="6",
        bottom_shell_layers="5",
        top_surface_speed="25",
        top_surface_pattern="monotonicline",
        bridge_speed="20",
        sparse_infill_density="30%",
    )
    if front:
        for key, values in PLA.items():
            cfg[key] = values * count
        cfg.update(
            default_filament_profile=cfg["filament_settings_id"].copy(),
            bridge_angle="180",
            flush_volumes_matrix=["0", "272", "570", "0"],
        )
    else:
        cfg.update(
            flush_volumes_matrix=["0"],
            enable_support="1",
            support_type="normal(auto)",
            support_style="snug",
            support_on_build_plate_only="1",
            support_threshold_angle="35",
            support_filament="1",
            support_interface_filament="1",
            support_interface_top_layers="3",
            support_top_z_distance="0.2",
            support_interface_spacing="0.25",
            support_object_xy_distance="0.35",
            support_base_pattern_spacing="1.8",
            support_remove_small_overhang="0",
        )
    return cfg


def write(directory=OUTPUT):
    directory.mkdir(parents=True, exist_ok=True)
    black, white, orange = lock.halves()
    front = mesh_of(white + orange)
    back = mesh_of(black)
    np.testing.assert_allclose(
        back.bounds[:, 2], [-rear.PROJECTION, lock.SEAM + lock.TIP], atol=1e-5
    )
    for name, part in [(FRONT, front), (BACK, back)]:
        (directory / (name + ".stl")).write_bytes(common.stl(part))
    step = mini.FACE + 0.6 - lock.SEAM
    top = mini.SCALE_RIM - lock.SEAM
    heights = (
        f"object_id=1|0;0.2;{step - 0.001:.3f};0.2;{step:g};0.1;{top:g};0.1\n".encode()
    )
    common.color_part(
        directory / (FRONT + ".3mf"),
        front,
        [
            ("White core and catch", mesh_of(white)),
            ("Orange engraved face", mesh_of(orange)),
        ],
        [lock.WHITE, lock.ORANGE],
        "01 GRIGRI Mini front - PLA",
        "Print both PLA volumes together, face up. Keep all three slots free of supports. Keychain only.",
        layer_heights=heights,
        print_profile=settings(True),
    )
    common.color_part(
        directory / (BACK + ".3mf"),
        back,
        [("Black back with studs", back)],
        [lock.BLACK],
        "02 GRIGRI Mini back - PETG",
        "Print with all studs up and the grip on the bed. Remove supports below the plate. Keychain only.",
        print_profile=settings(False),
    )


if __name__ == "__main__":
    write()
