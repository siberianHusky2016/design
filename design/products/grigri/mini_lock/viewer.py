"""Standalone viewer of the lock, including a section through the moving leaf."""

import json
from pathlib import Path

from design.core.geometry import mesh
from design.core.viewer import three_library

from .. import mini
from ..viewer import geometry
from . import model as lock
from .printing import OUTPUT


def write(directory=OUTPUT, *, one_plate=False):
    back, core, shell = lock.fixed_parts()
    if one_plate:
        core, shell = (core + shell).split_by_plane((0, 0, -1), -mini.SCALE_SEAT)
    spring = lock.place(lock.catch(), lock.STUDS[-1])
    point = lock.SEAM + lock.HEIGHT - 0.01
    cut = core.trim_by_plane((0, 0, -1), -point)
    bases = back.trim_by_plane((0, 0, 1), lock.SEAM + 0.001).trim_by_plane(
        (0, 0, -1), -point
    )
    parts = [
        ("Back", back, "#262a30"),
        ("Core", core, "#e3e4e5"),
        ("Face", shell, lock.ORANGE),
        ("Split ring", lock.m.split_ring(), "#bcbfc1"),
        ("Socket section", cut, "#e3e4e5"),
        ("Stem section", bases, "#262a30"),
        ("Catch", spring, "#007d79"),
    ]
    data = {
        "finishes": {},
        "parts": [
            geometry(
                {
                    "name": name,
                    "group": "mini",
                    "mesh": mesh(body),
                    "color": color,
                    "explode": [0, 0, 0],
                }
            )
            for name, body, color in parts
        ],
        "travel": lock.TRAVEL,
        "root": lock.STUDS[-1][1] + lock.ROOT,
        "arm": lock.TOOTH_Y - lock.ROOT,
        "bends": [lock.flex(i * lock.TRAVEL / 390) for i in range(391)],
    }
    # Reuse the family's local three.js renderer and lighting.
    source = Path(__file__).parent.parent.joinpath("viewer.html.in").read_text()
    base = source[
        source.index("const T=THREE, V=") : source.index(
            "const parts=data.parts.map(makePart)"
        )
    ]
    template = Path(__file__).with_name("viewer.html.in").read_text()
    instructions = (
        "The A1 prints both halves on one bed, in order. The front changes from white to orange PLA at 6 mm. The back uses black PETG."
        if one_plate
        else "Print the white core and orange cover together. Print the black back separately with the studs up."
    )
    template = template.replace("__PLATES__", instructions)
    page = template.replace("__LIB__", three_library()).replace("__SCENE__", base)
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "Assembly.html").write_text(
        page.replace("__DATA__", json.dumps(data, separators=(",", ":")))
    )


if __name__ == "__main__":
    write()
