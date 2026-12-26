"""Read fresh copies of the A1 and P1S PETG settings for each build.

These are the Bambu Studio project settings used in the original A1 two-slot
PETG Basic and P1S three-slot Generic PETG kits. No geometry is loaded.
"""

import json
from pathlib import Path

_PROFILES = Path(__file__).with_name("profiles")


def _read(machine, count):
    path = _PROFILES / f"{machine.lower()}-petg.json"
    settings = json.loads(path.read_text(encoding="utf-8"))
    if (
        settings["printer_model"] != f"Bambu Lab {machine}"
        or settings["nozzle_diameter"] != ["0.4"]
        or settings["filament_type"] != ["PETG"] * count
    ):
        raise ValueError(f"Expected {count}-slot {machine} 0.4 mm PETG in {path}")
    return settings


def a1_petg():
    """Two PETG Basic slots, white then black."""
    return _read("A1", 2)


def add_third_slot(config):
    """Copy only the second filament's settings, preserving machine axes."""
    for k, v in config.items():
        if (
            isinstance(v, list)
            and len(v) == 2
            and not k.startswith("machine_")
            and k != "start_end_points"
        ):
            v.append(v[-1])
    for key in ("inherits_group", "different_settings_to_system"):
        config[key].insert(-1, "")
    config["filament_self_index"] = ["1", "2", "3"]


def p1s_petg(colors):
    """Original fit gauge and multicolor plate settings."""
    config = _read("P1S", 3)
    config.update(
        # Retain the template's unused PETG slots for the single-plate gauge.
        filament_colour=colors + config["filament_colour"][len(colors) :],
        extruder_colour=colors[:1],
        layer_height="0.2",
        initial_layer_print_height="0.2",
        wall_generator="arachne",
        wall_loops="3",
        sparse_infill_density="15%",
        elefant_foot_compensation="0.15",
        brim_type="no_brim",
        enable_support="0",
        enable_prime_tower="0",
        wipe_tower_x=["15"] * 3,
        wipe_tower_y=["220"] * 3,
        different_settings_to_system=[
            "brim_type;enable_prime_tower;wall_generator;wall_loops",
            "",
            "",
            "",
            "",
        ],
    )
    return config
