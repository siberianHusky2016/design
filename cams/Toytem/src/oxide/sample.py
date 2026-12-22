"""Full-scale test print of the two T feet, loop sockets and actual snap clip."""

import numpy as np
import trimesh as tm
from shapely.geometry import box

from cams.Toytem.src import toytem as t
from shared.cams import model as m

from . import OUTPUT, model, plates


def gauge():
    # Preserve the build direction, all mating surfaces and the centre stop.
    # A bridge joins the two cropped rails above the trigger stop, leaving
    # the final 1.5 mm of clearance. The loop ends just below its sockets.
    parts = {k: v for k, _, v in model.frame()}
    rail = parts["One-piece stem"].trim_by_plane((0, -1, 0), 99.5)
    rail += m.prism(box(-7, -101.5, 7, -99.5), 12.8, -6.4)
    # Blank the lettering so the crop does not leave fragments of the logo.
    plain = parts["Thumb saddle"] + m.prism(t.marking(), 0.65, 5.75)
    saddle = plain ^ m.prism(box(-18.5, -131.2, 18.5, -100), 16, -8)
    key = parts["Snap clip"]
    for obj in (rail, saddle, key):
        assert len(obj.decompose()) == 1
    assert (rail ^ saddle).volume() < 1e-5
    assert ((rail + saddle) ^ key).volume() < 1e-5
    yield "One-piece stem", rail, 91, 138
    yield "Thumb saddle", saddle, 157, 138
    yield "Snap clip", key, 124, 102


def export(rebuild=True):
    pieces = []
    for name, part, x, y in gauge():
        mesh = m.mesh_of(plates.orient(name, part))
        low, high = mesh.bounds
        mesh.apply_translation(
            (x - (low[0] + high[0]) / 2, y - (low[1] + high[1]) / 2, -low[2])
        )
        pieces.append(mesh)
    output = OUTPUT / "Thumb-fit.stl"
    raw = tm.util.concatenate(pieces).export(file_type="stl")
    if rebuild:
        output.write_bytes(raw)
    else:
        assert output.read_bytes() == raw, output
    sample = tm.load_mesh(output)
    assert sample.body_count == 3 and sample.is_volume
    assert all(np.isclose(obj.bounds[0, 2], 0) for obj in sample.split())
    print(output.name, sample.extents.round(3), "mm, three closed pieces")
    return output
