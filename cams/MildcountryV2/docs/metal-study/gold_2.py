"""MildCountry V2.2 Gold #2. Dimensions in mm, fixed axes as in src/model.py.

Run gold_2_export.py for the A1 project and STLs, then gold_2_view.py for the viewer.
This is an unloaded mechanical toy. Never use it for climbing or load support.
"""

from functools import lru_cache
from pathlib import Path

import numpy as np
import trimesh

import gold_2_head as head
import gold_2_stem as stem
import gold_2_trigger as grip
import mechanism as a

m = a.m
GOLD = m.SIZES[2]
HERE = Path(__file__).resolve().parent
TITLE = "MildCountry V2.2 Gold 2"
PROJECT = HERE / (TITLE + " A1.3mf")
ARCHIVE = HERE / (TITLE + " STLs.zip")
VIEW = HERE / "gold-2-v22.html"
COLORS = {"Black": "#181A1D", "White": "#F7F7F4", "Gold": "#E7A41D"}
SCREW_LENGTH = 2 * a.INCH
HEAD_DIAMETER = 7.0
HEAD_HEIGHT = 2.65
# A through D are the four free gaps from bridge to end plate on each side.
NOMINAL = (0.1, 0.1, 0.1, 0.1)


def stack(gaps=NOMINAL):
    """Inner wire face, spacer start and outer wire face, from the midplane."""
    assert min(gaps) >= 0 and np.isclose(sum(gaps), 0.4)
    inside = a.SIDE + 4 + m.LAYER + gaps[0]
    spacer = inside + gaps[1]
    outside = spacer + head.SPACER + gaps[2]
    assert np.isclose(outside + m.LAYER + 4 + gaps[3], head.FACE)
    return inside, spacer, outside


@lru_cache(None)
def build(gaps=NOMINAL, *, head=head, stem=stem):
    """Use the same stack and part numbering for both Gold revisions."""
    inner, washer, outer = stack(gaps)
    parts = [
        a.Item("Stem", stem.stem(), m.front(a.SIDE), COLORS["Black"], "fixed"),
        a.Item("Bridge", stem.bridge(), a.pose(z=-a.SIDE), COLORS["Black"], "fixed"),
        a.Item(
            "Trigger",
            grip.trigger(),
            m.front(m.TRIGGER, -GOLD.rest),
            COLORS["White"],
            "slider",
        ),
    ]
    for s, name in m.SIDES:
        parts.extend(
            [
                a.Item(
                    name + " inner lobe",
                    head.lobe(),
                    a.pose(m.HALF, 0, s * inner, side=-s, mirror=-1),
                    COLORS["Gold"],
                    "inner",
                ),
                a.Item(
                    name + " spacer",
                    head.spacer(),
                    a.pose(z=s * washer, side=s),
                    COLORS["White"],
                    "fixed",
                ),
                a.Item(
                    name + " outer lobe",
                    head.lobe(),
                    a.pose(-m.HALF, 0, s * outer, side=s),
                    COLORS["Gold"],
                    "outer",
                ),
                a.Item(
                    name + " cap",
                    head.plate(),
                    a.pose(z=s * (head.FACE + head.PLATE), side=-s),
                    COLORS["White"],
                    "fixed",
                ),
            ]
        )
    for h, axis in [(-1, "A"), (1, "B")]:
        parts.append(
            a.Item(
                "Axle " + axis,
                head.axle(h),
                a.pose(x=h * m.HALF),
                COLORS["White"],
                "fixed",
            )
        )
    return tuple(parts)


@lru_cache(None)
def materials(number):
    """Local volumes for one print object, before any handedness transform."""
    if number == 1:
        return stem.stem_materials()
    if number == 3:
        return grip.trigger_materials()
    p = build()[number - 1]
    return [(p.name, next(k for k, v in COLORS.items() if v == p.color), p.solid)]


def mesh(solid):
    """Lettering and a color fill can contain several disjoint closed shells."""
    assert solid.status() == a.md.Error.NoError and not solid.is_empty()
    raw = solid.to_mesh()
    out = trimesh.Trimesh(raw.vert_properties[:, :3], raw.tri_verts, process=False)
    assert out.is_watertight and out.is_volume and out.is_winding_consistent
    return out


@lru_cache(None)
def hardware():
    """Full-length #6-32 screw and plain machine nut. Threads are envelopes."""
    r = HEAD_DIAMETER / 2
    h = HEAD_HEIGHT
    screw = a.turn(
        [
            (0, 0),
            (r - 0.12, 0),
            (r, 0.12),
            (r, 0.50),
            (r - 0.20, 1.20),
            (r - 0.75, 1.95),
            (r - 1.45, 2.42),
            (r - 2.10, h),
            (0, h),
        ]
    )
    recess = a.md.Manifold.cube((2.1, 2.1, 2.0), True).translate((0, 0, h - 0.5))
    screw = (screw - recess) + a.post(a.THREAD, SCREW_LENGTH + 0.05, -SCREW_LENGTH)
    nut = a.hexagon(a.NUT_AF, a.NUT_H, -a.NUT_H) - a.post(a.THREAD + 0.04, 4, -3.5)
    return tuple(
        a.Item(name, solid.rotate((-90, 0, 0)), a.pose(y=-station), "#8896A3", "fixed")
        for name, solid, station in [
            ("#6-32 × 2 in screw", screw, stem.HEAD_SEAT),
            ("#6-32 hex nut", nut, stem.NUT_SEAT),
        ]
    )


def transforms(t, gaps=NOMINAL, *, parts=None):
    if parts is None:
        parts = build(gaps)
    move = {"fixed": a.pose(), "slider": a.pose(y=GOLD.rest - GOLD.pull(t))}
    for h, group in ((-1, "inner"), (1, "outer")):
        move[group] = a.pose(x=-h * m.HALF, a=-h * t * GOLD.sweep) @ a.pose(
            x=h * m.HALF
        )
    return [move[p.group] @ p.matrix for p in parts + hardware()]


def paths(t, frames=False, gaps=NOMINAL):
    i, _, o = stack(gaps)
    for sign, side in m.SIDES:
        for h, which in ((-1, "inner"), (1, "outer")):
            p = grip.wire_path(GOLD, t, sign, h, frames=frames, inner=i, outer=o)
            yield side + " " + which, p


def lines(t):
    """Place each return at the groove on the axle in the curved slot."""
    wires = [(n + " wire", "#788995", a.WIRE, p) for n, p in paths(t)]
    ring = head.ring_path(t)
    for side, name in m.SIDES:
        for h, label, z in ((-1, "inner", 8.2), (1, "outer", 26.6)):
            path = [(h * (x - m.HALF), y, side * z) for x, y in ring]
            wires.append((name + " " + label + " return", "#963A1D", 1.0, path))
    return wires
