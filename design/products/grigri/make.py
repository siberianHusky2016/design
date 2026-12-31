"""Generate the print projects and standalone viewer for the GRIGRI souvenirs."""

import numpy as np

from design.core.geometry import mesh, mesh_of
from design.core.viewer import ROOT

from . import model as m

OUTPUT = ROOT / "build/grigri/v3"


def scene(include_reference=True):
    from . import clip

    parts = clip.records()
    if include_reference:
        from . import reference

        parts.extend(reference.parts())
    for p in [
        *m.kit(),
        m.cam_letters(),
        *m.hardware(),
        *m.miniature(projecting=True),
        m.Part("20 mm split ring", m.split_ring(), m.STEEL, "ring"),
    ]:
        geom = mesh(p.body) if p.group == "mini" else mesh_of(p.body)
        parts.append(
            {
                "name": p.name,
                "mesh": geom,
                "color": p.color,
                "group": p.group,
                "explode": [0, 0, p.lift],
                "inside": p.inside,
            }
        )
    frames = []
    for a in np.linspace(0, m.THROW, 101):
        points = m.band.pose(0, a).points + m.C
        frames.append(np.column_stack((points, np.full(len(points), m.RING_Z))))
    return parts, m.PIVOTS, frames


if __name__ == "__main__":
    from .export import miniature_glb, reference_glb
    from .printing import desk, keychain
    from .viewer import write_viewer

    OUTPUT.mkdir(parents=True, exist_ok=True)
    desk(OUTPUT)
    keychain(OUTPUT)

    parts, pivots, paths = scene()
    reference_glb(OUTPUT, [p for p in parts if p["group"] == "reference"])
    miniature_glb(OUTPUT, [p for p in parts if p["group"] == "mini"])
    write_viewer(OUTPUT, parts, pivots, paths)
