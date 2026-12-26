"""Print IDs, material assignments and mesh identity across the live family."""

from dataclasses import replace
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from cams.Toytem.src.v3 import export
from design.core.geometry import mesh_of
from design.products.toytem import printing
from design.products.toytem.assemblies.cam import Toytem
from design.products.toytem.specs import RED, SIZES
from shared.cams.paths import ROOT, TOYTEM

# Keep the service IDs stable across the CAD, instructions and both split plates.
NAMES = (
    "Frame",
    "Trigger face",
    "Trigger back",
    "Axle sleeve",
    "Nut cap",
    "Front spring",
    "Rear spring",
    "Front inner lobe",
    "Front outer lobe",
    "Rear inner lobe",
    "Rear outer lobe",
    "Spare front spring",
    "Spare rear spring",
    "Front pivot pin",
    "Rear pivot pin",
    "Trigger logo cover",
    "Trigger nut cover",
)
IDS = frozenset(range(1, len(NAMES) + 1))
LOBES = frozenset(range(8, 12))


def verify_red():
    """Opt-in check of the Red release. A future shared part can change independently."""
    if not __debug__:
        raise RuntimeError(
            "Red verification requires assertions. Run Python without -O."
        )
    manifest = ROOT / "releases/toytem/v3.10/SHA256SUMS"
    entries = [row.split(maxsplit=1) for row in manifest.read_text().splitlines()]
    expected = {name: digest for digest, name in entries}
    assert len(expected) == 4, manifest
    cam = Toytem(RED)
    spec = printing.plate_spec(cam)
    zones = export.layout(cam.print_parts(), spec=spec)
    # Never write into the checked-in Red kit. Compare the compressed files,
    # including the profile, support painting, full STL set and both cap options.
    with TemporaryDirectory() as temp:
        output = Path(temp)
        export.write_project(
            zones,
            output / f"{export.TITLE} A1.3mf",
            output / f"{export.TITLE} STLs.zip",
            spec=spec,
            include_caps=True,
        )
        assert {f.name for f in output.iterdir()} == expected.keys(), manifest
        for name, digest in expected.items():
            for path in (TOYTEM / "prints/Red-V3" / name, output / name):
                assert sha256(path.read_bytes()).hexdigest() == digest, path
    print(
        "Red V3.10 release and fresh build match all four SHA-256 entries.",
        flush=True,
    )


def _meshes(cam):
    """Include winding and print orientation. Volume alone misses handedness."""
    parts = cam.print_parts()
    ids = {}
    for i, (name, color, solid, support) in enumerate(parts, 1):
        assert name == NAMES[i - 1] and support == (i == 1), (cam.title, i, name)
        assert color == ("white" if 4 <= i <= 13 else "black"), (cam.title, i, color)
        body = mesh_of(solid)
        assert abs(body.bounds[0, 2]) < 1e-5 and body.volume > 0
        ids[i] = sha256(body.triangles.astype("<f4").tobytes()).digest()
    assert ids.keys() == IDS
    assert ids[6] == ids[12] and ids[7] == ids[13], cam.title
    assert ids[14] == ids[15], cam.title
    return ids


def _plates(cam):
    # One common frame mesh belongs on the size plate because its stripe changes.
    full = printing.plate_spec(cam)
    sized = printing.plate_spec(cam, "sized")
    common = printing.plate_spec(cam, "shared")
    assert cam.sized_ids == LOBES and cam.shared_ids == IDS - LOBES
    assert common.numbers == cam.shared_ids - {1}
    assert sized.numbers == cam.sized_ids | {1}
    assert full.numbers == sized.numbers | common.numbers == IDS
    for spec in (full, sized):
        assert spec.accent == cam.spec.name.lower() and spec.color == cam.spec.color
        assert spec.clock_deg == cam.spec.clock_deg


def check(cams):
    # A single-size run still checks compatibility with its two live neighbors.
    members = {k: Toytem(s) for k, s in SIZES.items()}
    assert len({c.spec.size for c in cams}) == len(cams)
    for cam in cams:
        assert members[cam.spec.size].spec.name == cam.spec.name
        members[cam.spec.size] = cam
    fingerprints = {}
    for size, cam in members.items():
        _plates(cam)
        fingerprints[size] = _meshes(cam)
    for i in IDS:
        variants = {parts[i] for parts in fingerprints.values()}
        assert len(variants) == (len(members) if i in LOBES else 1), (i, NAMES[i - 1])
    # A change to Blue's window must propagate to all four of its lobes only.
    small = members["1.25"]
    x0, x1, y, r = small.spec.window
    updated = replace(small.spec, window=(x0, x1, y, r - 0.10))
    changed = _meshes(Toytem(updated))
    assert {i for i in IDS if changed[i] != fingerprints["1.25"][i]} == LOBES
    for size, cam in members.items():
        assert _meshes(Toytem(cam.spec)) == fingerprints[size], size
    print(
        "17 stable print IDs. 13 shared meshes. Only Blue lobes 08–11 changed in the window test.",
        flush=True,
    )
