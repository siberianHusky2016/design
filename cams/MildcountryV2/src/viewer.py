"""Rebuild the offline parts viewer. Its print IDs match build() and the plate maps."""

import base64
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))

from cams.MildcountryV2.src import model
from shared.cams.model import mesh_of

# Use the exact mechanism at each position offered by the control, including
# nonlinear trigger travel and the changing lengths of the return elements.
STEPS = 100


def encode(values, dtype="<f4"):
    return base64.b64encode(np.asarray(values, dtype=dtype).tobytes()).decode("ascii")


def three_library():
    """Reuse the MIT-licensed offline renderer already distributed in this repository."""
    shared = (ROOT / "shared/cams/docs/assembly.html").read_text()
    start = shared.index("<!--\nThe MIT License")
    end = shared.index("</script>", start) + len("</script>")
    library = shared[start:end]
    assert "three.js authors" in library and "THREE" in library
    return library


def paint(part, mesh, spec):
    """Index the faces of the optional silver treads, loop and inset lettering."""

    def faces(mask):
        return encode(np.flatnonzero(mask), "<u4")

    if part.group in ("inner", "outer"):
        x, y, _ = mesh.triangles_center.T
        radius = spec.radius * np.exp(-0.258 * np.arctan2(y, x))
        tread = (np.abs(mesh.face_normals[:, 2]) < 0.1) & (np.hypot(x, y) > radius - 1.5)
        return ((model.SILVER, faces(tread)),)
    if part.name == "Stem":
        stem = mesh.copy().apply_transform(part.matrix)
        x = stem.triangles[:, :, 0]
        engraving = (np.isclose(x, -4.4) | np.isclose(np.abs(x), 3.8)).any(axis=1)
        engraving &= stem.triangles_center[:, 1] < -spec.rest
        # The renderer clips these triangles at a level paint line. Include
        # triangles crossing it so their long diagonals never form a sawtooth.
        loop = stem.triangles[:, :, 1].min(axis=1) < -spec.saddle - 2
        return ((model.SILVER, faces(loop & ~engraving)), ("#fff9e9", faces(~loop & engraving)))
    return ()


def geometry(mesh, part, spec):
    bits = 32 if len(mesh.vertices) > 65535 else 16
    return (
        encode(mesh.vertices),
        encode(mesh.faces, "<u4" if bits == 32 else "<u2"),
        bits,
        paint(part, mesh, spec),
    )


def assembly_info(name):
    """Exploded displacement (mm) and assembly note, indexed by the part's kit name."""
    fixed = {
        "Stem": (
            [0, -20, 0],
            "Face MILDCOUNTRY forward. The recessed track on the back guides the trigger pin.",
        ),
        "Head bridge": (
            [0, 0, 0],
            "Seat the narrow end of the stem between the two arms of the bridge.",
        ),
        "Trigger front": (
            [-52, -20, 0],
            "Face the smooth side forward. The closer pair of holes takes the inner lobe cords.",
        ),
        "Trigger back": (
            [52, -20, 0],
            "Seat the stop pin in the central hole. The wider pair of holes takes the outer lobe cords.",
        ),
        "Stop pin": (
            [107, -20, 0],
            "Bond the pin only to the trigger back, flush with its outside face. Keep the tip free to slide in the stem track.",
        ),
        "Axle A": (
            [0, 0, 0],
            "The front shaft carries both outer lobes. It passes through the curved slots in the inner lobes.",
        ),
        "Axle B": (
            [0, 0, 0],
            "The rear shaft carries both inner lobes. It passes through the curved slots in the outer lobes.",
        ),
        "Short Axle A": (
            [0, 0, 0],
            "Use this short front shaft only in the two-lobe test. Fit the round bore of the outer lobe here.",
        ),
        "Short Axle B": (
            [0, 0, 0],
            "Use this short rear shaft only in the two-lobe test. Fit the round bore of the inner lobe here.",
        ),
    }
    if name in fixed:
        return fixed[name]
    side, detail = name.split(" ", 1)
    shift, note = {
        "inner lobe": (24, "Fit the round bore on axle B with the return stud facing the bridge."),
        "spacer A": (
            43,
            "Slide this ring onto axle A between the two lobes. Keep the cord paths clear.",
        ),
        "spacer B": (
            43,
            "Slide this ring onto axle B between the two lobes. Keep the cord paths clear.",
        ),
        "outer lobe": (65, "Fit the round bore on axle A with the return stud facing the end plate."),
        "end plate": (
            88,
            "Face the two recessed rings outward. Check that both lobes turn freely before securing the plate.",
        ),
    }[detail]
    return [0, 0, shift * {"Left": -1, "Right": 1}[side]], note


def movement(matrices):
    assert matrices.shape == (STEPS + 1, 4, 4)
    # Store 3x4 affine transforms. Only moving components require all 101.
    compact = matrices[:, :3, :]
    if np.allclose(compact[:1], compact, rtol=0, atol=1e-8):
        compact = compact[:1]
    return encode(compact)


def routing(paths):
    """Rows of [start index, end index) into an xyz buffer for each mechanism pose."""
    supply = []
    for first, *others in zip(*paths, strict=True):
        name, color, diameter, _ = first
        points, offsets = [], [0]
        for n, c, d, path in (first, *others):
            assert (name, color, diameter) == (n, c, d)
            assert len(path) >= 2
            points.extend(path)
            offsets.append(len(points))
        if name.endswith(" cord"):
            color = "#737c85"
        supply.append(
            {
                "name": name,
                "color": color,
                "diameter": diameter,
                "offsets": offsets,
                "points": encode(points),
            }
        )
    return supply


def dataset(size, shapes, prototype=False):
    kit = model.build(size)
    numbers = {p.name: i for i, p in enumerate(kit, 1)}
    parts = model.prototype() if prototype else kit
    steps = np.linspace(0, 1, STEPS + 1)
    mats = np.array([model.transforms(size, float(t)) for t in steps])
    assert mats.shape == (STEPS + 1, len(kit), 4, 4)
    assert np.allclose(mats[0], [p.matrix for p in kit])
    records = []
    for part in parts:
        number = numbers.setdefault(part.name, len(numbers) + 1)
        if number > len(kit):
            # The two short shafts have their own fixed poses and print IDs.
            assert prototype and part.group == "fixed"
            transforms = np.repeat(part.matrix[None], STEPS + 1, axis=0)
        else:
            transforms = mats[:, number - 1]
        mesh = mesh_of(part.solid)
        shape = geometry(mesh, part, model.SIZES[size])
        material = "Black" if prototype else model.filament(part)
        shift, note = assembly_info(part.name)
        records.append(
            {
                "name": part.name,
                "number": number,
                "note": note,
                "shift": shift,
                "trim": -model.SIZES[size].saddle - 2 if part.name == "Stem" else None,
                "color": model.PALETTE[material],
                "material": material,
                "plate": {"Black": 1, "Silver": 2}.get(material, 3),
                "shape": shapes.setdefault(shape, len(shapes)),
                "poses": movement(transforms),
            }
        )
    paths = routing([model.lines(size, float(t)) for t in steps])
    if prototype:
        paths = [p for p in paths if p["name"].startswith("Right ")]
    return {"parts": records, "routes": paths, "axles": [-model.HALF, model.HALF]}


def export():
    shapes = {}
    kits = {n: dataset(n, shapes) for n in range(1, 4)}
    kits["prototype"] = dataset(2, shapes, prototype=True)
    packed = json.dumps({"kits": kits, "shapes": list(shapes)}, separators=(",", ":"))
    template = (HERE / "viewer.html.in").read_text()
    html = template.replace("<!-- THREE -->", three_library()).replace("/* KITS */", packed)
    output = HERE.parent / "docs/assembly.html"
    output.parent.mkdir(exist_ok=True)
    output.write_text(html)
    print(f"{output.name} · {len(shapes)} unique shapes, {len(html) / 1e6:.1f} MB")


if __name__ == "__main__":
    export()
