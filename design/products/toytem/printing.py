"""Toytem A1 kits. Combine one shared batch with one frame and lobe set."""

from dataclasses import replace
from pathlib import Path

from cams.Toytem.src.v3 import check_plate as qa
from cams.Toytem.src.v3 import export as a1

from .specs import VERSION

# Frame geometry is shared, but its registered stripe color identifies a size.
SIZED_PARTS = frozenset((1, 8, 9, 10, 11))
SHARED_PARTS = frozenset(range(1, 17)) - SIZED_PARTS

# More time for the first layer, no crossing sparse infill and a denser
# interface under the rails. Never brim the spring coils.
PETG_SETTINGS = (
    ("initial_layer_speed", "20"),
    ("initial_layer_infill_speed", "30"),
    ("support_interface_spacing", "0.18"),
    ("brim_object_gap", "0.15"),
    ("sparse_infill_pattern", "gyroid"),
)
COMMON_TITLE = f"Toytem V{VERSION} Shared"


def is_red(cam):
    return cam.spec.size == "1.50" and cam.spec.name == "Red"


def projects(cam, out):
    base = Path(out)
    files = {
        "kit": base / f"{cam.title} A1.3mf",
        "fit": base / f"{cam.title} Spring fit A1.3mf",
        "sized": base / f"{cam.title} Sized parts A1.3mf",
        "stls": base / f"{cam.title} STLs.zip",
        "plate": base / "plate.png",
    }
    if is_red(cam):
        spec = plate_spec(cam, "red-springs")
        files["red-springs"] = base / f"{spec.title} A1.3mf"
        files["spring-map"] = base / "red-springs.png"
    return files


def common_projects(out):
    base = Path(out)
    return {
        "shared": base / f"{COMMON_TITLE} A1.3mf",
        "axle": base / f"Toytem V{VERSION} Axle upgrade A1.3mf",
        "trigger": base / f"Toytem V{VERSION} Trigger A1.3mf",
        "shared_stls": base / f"{COMMON_TITLE} STLs.zip",
    }


# All sizes share one bed arrangement, sized for the largest (Orange) lobes.
# The upper left is reserved for the separate cap. Keep the taller white
# sleeve last and the complete frame on its own brimmed group at right.
KIT_POSITIONS = (
    (1, 221.28, 128),
    (2, 176.75, 211),
    (3, 176.75, 137),
    (4, 76.6, 116),
    (5, 77.5, 14.9),
    (6, 77.5, 36.4),
    (7, 77.5, 62),
    (12, 77.5, 87.6),
    (13, 77.5, 144),
    *((8 + i, 34.56, 25.2 + 36.9 * i) for i in range(4)),
    (14, 175, 17),
    (15, 175, 40),
    (16, 40, 238),
)


def plate_spec(cam, kind="kit"):
    """Resolve the geometry and slot order for one print, independent of other kits."""
    if cam.legacy:
        if kind != "kit" or not is_red(cam):
            raise ValueError("Historical export is limited to the archived Red kit.")
        return a1.RED
    assert cam.shared_ids - {1} == SHARED_PARTS
    spec = a1.PlateSpec(
        title=cam.title,
        numbers=cam.sized_ids | cam.shared_ids,
        accent=cam.spec.name.lower(),
        color=cam.spec.color,
        frame=cam.frame,
        stem_masks=cam.stem_masks,
        stem_trim=cam.stem_trim,
        clock_deg=cam.clock_deg,
        grip=cam.grip,
        logo_part=cam.logo_part,
        keyed_grip=not cam.legacy,
        spring_spec=cam.spring_spec,
        axle_spec=cam.axle_spec,
        print_overrides=PETG_SETTINGS,
        mixed_name="1 - Frame and trigger",
    )
    if kind == "trigger":
        return replace(
            spec,
            title=f"Toytem V{VERSION} Trigger",
            numbers=frozenset((2, 3, 16)),
            positions=((2, 92, 128), (3, 128, 128), (16, 162, 128)),
            mixed_name="02 + 03 + 16 - Rear logo trigger",
            description="White logo on rear body 03. Black screw cover 16, no brim. Use white PETG in slot 1 and black in 2.",
            print_overrides=PETG_SETTINGS
            + (
                ("initial_layer_infill_speed", "20"),
                ("outer_wall_speed", "35"),
                ("inner_wall_speed", "50"),
                ("top_surface_speed", "35"),
                ("brim_width", "0"),
            ),
        )
    if kind == "shared":
        return replace(
            spec,
            title=COMMON_TITLE,
            numbers=SHARED_PARTS,
            black_brim="auto_brim",
            mixed_name="1 - Trigger, pins and cap",
            description="Keep both groups in place. Add one size set to finish the toy.",
        )
    if kind == "red-springs":
        if not is_red(cam):
            raise ValueError("The red spring plate fits Toytem Red 1.50 only.")
        # Print all four spirals first to avoid swapping on each white lobe
        # layer. The frame retains its support painting and bed coordinates.
        return replace(
            spec,
            title=f"{cam.title} Red springs",
            separate_springs=True,
            description=(
                "Keep all three groups in place. Print red springs and cap first, "
                "then the frame and trigger, then the white axle and lobes."
            ),
            positions=(
                (2, 172.75, 211),
                (3, 172.75, 137),
                (4, 22.8, 37),
                (5, 22.8, 92),
                (6, 20, 237.20),
                (7, 66, 237.20),
                *((8 + i, 60, 21.5 + 30.86 * i) for i in range(4)),
                (12, 20, 211.60),
                (13, 66, 211.60),
                (14, 162.75, 17),
                (15, 182.75, 17),
                (16, 43, 224),
            ),
        )
    if kind == "sized":
        return replace(
            spec,
            title=f"{cam.title} Sized parts",
            numbers=SIZED_PARTS,
            mixed_name="1 - Frame",
            description="Print the frame and all four lobes. Add one shared set to finish the toy.",
            positions=tuple((8 + i, 42.5, 194 - 44 * i) for i in range(4)),
        )
    if kind != "kit":
        raise ValueError(f"Unknown Toytem print job {kind!r}")
    # Keep the sleeve brim clear of the frame, with dedicated pin and eye brims.
    return replace(
        spec,
        positions=KIT_POSITIONS,
        black_brim_width=3.1,
        description=(
            "Keep all three groups in place. Print the accent cap first, "
            "then the frame and trigger, then the white springs and head."
        ),
    )


def _write(cam, files, kind, stls=None, plate=None):
    spec = plate_spec(cam, kind)
    zones = a1.layout(cam.print_parts(), spec=spec)
    a1.write_project(zones, files[kind], files[stls] if stls else None, spec=spec)
    if plate:
        a1.bed_map(
            zones,
            files[plate],
            spec=replace(spec, title=cam.title) if kind == "kit" else spec,
        )


def export(cam, out):
    """Export the complete one-plate kit, matching STLs, map and size set."""
    from . import fit

    files = projects(cam, out)
    fit.build(cam, files["fit"])
    _write(cam, files, "kit", "stls", "plate")
    _write(cam, files, "sized")
    if "red-springs" in files:
        _write(cam, files, "red-springs", plate="spring-map")
    return files


def export_shared(cam, out):
    """Generate the identical two-spool batch for any family member."""
    from . import axle_upgrade

    files = common_projects(out)
    _write(cam, files, "shared", "shared_stls")
    _write(cam, files, "trigger")
    axle_upgrade.build(cam, files["axle"])
    return files


def check_plate(cam, folder, kind="kit"):
    """Validate a Bambu Studio offline slice against this exact kit and its placement."""
    qa.check(Path(folder), cam.print_parts(), spec=plate_spec(cam, kind))
