"""Toytem A1 kits. Combine one shared batch with one frame and lobe set."""

from dataclasses import replace
from pathlib import Path

from cams.Toytem.src.v3 import check_plate as qa
from cams.Toytem.src.v3 import export as a1

from .specs import VERSION

# Frame geometry is shared, but its registered stripe color identifies a size.
SIZED_PARTS = frozenset((1, 8, 9, 10, 11))
SHARED_PARTS = a1.RED.numbers - SIZED_PARTS
COMMON_TITLE = f"Toytem V{VERSION} Shared"


def projects(cam, out):
    base = Path(out)
    return {
        "kit": base / f"{cam.title} A1.3mf",
        "sized": base / f"{cam.title} Sized parts A1.3mf",
        "stls": base / f"{cam.title} STLs.zip",
        "plate": base / "plate.png",
    }


def common_projects(out):
    base = Path(out)
    return {
        "shared": base / f"{COMMON_TITLE} A1.3mf",
        "shared_stls": base / f"{COMMON_TITLE} STLs.zip",
    }


def _positions(parts):
    """Fit four lobes between the springs. Keep the original bed if it fits."""
    height = max(
        blank.bounding_box()[4] - blank.bounding_box()[1]
        for _, _, blank, _ in parts[7:11]
    )
    if height < 30:
        return ()
    # The A1 auto brim reaches Y40.5 at the bottom of the column.
    # Keep the original X coordinates to preserve the sequential clearance.
    pitch = height + 4.5
    lobes = tuple((8 + i, 42.5, 146.5 + (1.5 - i) * pitch) for i in range(4))
    return ((6, 24.5, 235), (7, 60.5, 235), *lobes, (12, 24.5, 58), (13, 60.5, 58))


def plate_spec(cam, kind="kit"):
    """Resolve the geometry and slot order for one print, independent of other kits."""
    if kind == "shared":
        return a1.PlateSpec(
            title=COMMON_TITLE,
            numbers=SHARED_PARTS,
            mixed_name="1 - Triggers, pins and covers",
            description="Keep both groups in place. Add one size set to finish the toy.",
        )
    assert set(cam.shared_ids) - {1} == SHARED_PARTS
    spec = a1.PlateSpec(
        title=cam.title,
        accent=cam.spec.name.lower(),
        color=cam.spec.color,
        frame=cam.frame,
        stem_masks=cam.stem_masks,
        stem_trim=cam.stem_trim,
        clock_deg=cam.spec.clock_deg,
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
    # Use the original internal project title and exact plate transforms for Red.
    # The file names and map state the family version, with no mesh migration.
    title = (
        a1.TITLE if cam.spec.name == "Red" and cam.spec.size == "1.50" else cam.title
    )
    return replace(spec, title=title, positions=_positions(cam.print_parts()))


def _write(cam, files, kind, stls=None):
    spec = plate_spec(cam, kind)
    zones = a1.layout(cam.print_parts(), spec=spec)
    a1.write_project(zones, files[kind], files[stls] if stls else None, spec=spec)
    if kind == "kit":
        a1.bed_map(zones, files["plate"], spec=replace(spec, title=cam.title))


def export(cam, out):
    """Export the complete one-plate kit, matching STLs, map and size set."""
    files = projects(cam, out)
    _write(cam, files, "kit", "stls")
    _write(cam, files, "sized")
    return files


def export_shared(cam, out):
    """Generate the identical two-spool batch for any family member."""
    files = common_projects(out)
    _write(cam, files, "shared", "shared_stls")
    return files


def check_plate(cam, folder, kind="kit"):
    """Validate a Bambu Studio offline slice against this exact kit and its placement."""
    qa.check(Path(folder), cam.print_parts(), spec=plate_spec(cam, kind))
