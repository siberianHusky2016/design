"""Poppy square squeeze concept. The pivot stack is shared with the short-screw test.
All lengths in millimetres. Positive X points to the inner-pair button.
The springs are separate render regions of the same frame. No print release.
"""

from functools import lru_cache
from math import cos, radians, sin, sqrt

import numpy as np
import trimesh as tm
from shapely import LineString, Polygon, box
from shapely.affinity import rotate, scale, translate
from shapely.ops import unary_union

from design.core.geometry import circle, mesh_of, prism
from design.products.toytem.parts.geometry import smooth

from . import leaf, pivot

MAX = leaf.MAX
SIDE = 64.0
CREST = 11.6
TIP = 24.0
# Spring follower and finger grip are separate crosspieces on each rocker.
PX, PY = 13.6, -10.8
R = 2.50
PIN = 1.38
Z_IN = pivot.HALF + pivot.PLAY / 3
Z_OUT = Z_IN + pivot.FAN + pivot.PLAY / 3
FINISH = {
    "Block": ("Center block", "485766", 0.02, 0.49),
    "Sleeve": ("Flanged sleeve", "edaa40", 0.02, 0.38),
    "Screw": ("Round-head screw", "c5cbd4", 0.77, 0.32),
    "Nut": ("Hex nut", "919cae", 0.73, 0.39),
    "Outer": ("Outer rocker", "0A9D90", 0.02, 0.38),
    "Inner": ("Inner rocker", "65D6BA", 0.02, 0.40),
    "Button": ("Squeeze button", "FE7036", 0.025, 0.35),
    "Follower": ("Spring follower", "405260", 0.02, 0.40),
    "Spring": ("Leaf spring", "E6B342", 0.035, 0.4),
}


def rot(deg):
    c, s = cos(radians(deg)), sin(radians(deg))
    return np.array([[c, -s], [s, c]])


def key(r, x, y):
    return circle(2 * r, x, y) & box(x - r, y - r * 0.76, x + r, y + r * 0.76)


def rounded(p, r):
    return p.buffer(-r, join_style="mitre").buffer(r, quad_segs=7)


def pad_outline():
    """Five transverse ribs on the curved outside of the lower grip."""
    body = rounded(box(-3.25, -5.50, 4.87, 5.50), 2.2)
    for y in np.linspace(-3.3, 3.3, 5):
        body |= circle(0.94, 4.77, y)
    body -= rounded(box(2.07, -2.80, 3.63, 2.80), 0.70)
    for y in (-3.47, 3.47):
        body -= rounded(box(-1.94, y - 0.84, 1.12, y + 0.84), 0.72)
    return rotate(body, 11, origin=(0, 0))


PAD = pad_outline()
GX, GY = SIDE / 2 - PAD.bounds[2], -26.0


@lru_cache(None)
def fan():
    """Right lobe. Size the tread independently of the existing axle."""
    arc = smooth(
        [
            (23.95, -4.8),
            (22.6, 0.2),
            (19.6, 5.0),
            (15.2, 9.50),
            (10.5, 11.55),
            (6.65, 11.2),
            (2.6, 9.84),
            (-0.18, 7.56),
        ],
        100,
    )
    heel = smooth(
        [
            (-0.18, 7.56),
            (-4.44, 4.4),
            (-5.73, 1.3),
            (-5.05, -2.8),
            (-2.28, -5.03),
            (1.5, -5.52),
            (7, -4.76),
            (14, -4.3),
            (20, -5.04),
            (22.76, -5.76),
            (23.95, -4.8),
        ],
        73,
    )
    outline = Polygon(np.vstack([arc, heel[1:-1]]))
    # Deep, rounded lightening windows leave radial spokes and a solid bearing.
    windows = outline.buffer(-2.35) - circle(13.5)
    for angle in [7, 26, 48]:
        direction = rot(angle) @ [30.0, 0.0]
        windows -= LineString([(0, 0), direction]).buffer(0.89)
    holes = [rounded(p, 1.03) for p in windows.geoms if p.area > 8]
    teeth = []
    rim = LineString(arc)
    for t in np.linspace(0.047, 0.96, 14):
        p = rim.interpolate(t, normalized=True)
        teeth.append(circle(1.65, p.x, p.y))
    shape = outline - unary_union(teeth + holes)
    shape = scale(
        shape, xfact=TIP / shape.bounds[2], yfact=CREST / shape.bounds[3], origin=(0, 0)
    )
    return shape - circle(pivot.HUB)


def right_rocker():
    path = smooth([(3.4, -3.25), (8.6, -6.6), (PX, PY), (20.5, -17.3), (GX, GY)], 30)
    bridge = LineString(path).buffer(2.15, quad_segs=9)
    hub = circle(6.55, PX, PY) | circle(6.94, GX, GY)
    profile = (fan() | bridge | hub).buffer(0.64).buffer(-0.64)
    slot = LineString([path[17], path[22]]).buffer(0.83, quad_segs=8)
    return (
        profile.simplify(0.009)
        - slot
        - key(PIN, PX, PY).buffer(0.18)
        - key(1.61, GX, GY).buffer(0.18)
        - circle(pivot.HUB)
    )


def crosspiece(span, shape, peg):
    h = span - 0.18
    return prism(shape, 2 * h, -h) + prism(peg, 2 * (span + 1.53), -(span + 1.53))


def frame():
    # Keep both original slots, screw holes and bearing faces.
    top = pivot.center().trim_by_plane((0, 1, 0), -5.90)
    y0 = leaf.ROOT[1]
    root = box(-2.55, y0 - 2.5, 2.55, y0 - 0.32)
    stem = box(-1.06, y0 - 1, 1.06, -5.1)
    # A wider rounded eye balances the wider crown and keeps the original roots.
    bottom = CREST - SIDE
    eye = rounded(box(-8.4, bottom, 8.4, y0 - 0.34), 4.6) - rounded(
        box(-5.7, bottom + 2.1, 5.7, y0 - 2.44), 2.63
    )
    frame = top + prism(stem, 8.6, -4.3) + prism(root | eye, 5.8, -2.9)
    # Sliding-contact springs meet a matching plane on a continuous root.
    ang = radians(leaf.ANGLE)
    v = np.array([sin(ang), cos(ang)])
    h = 0.5 * leaf.THICK * np.array([cos(ang), -sin(ang)])
    a = leaf.ROOT
    foot = Polygon([a - h, a + h, a + h - v * 1.45, a - h - v * 1.45])
    frame += prism(
        foot | scale(foot, xfact=-1, origin=(0, 0)), leaf.WIDTH, -leaf.WIDTH / 2
    )
    # Landing pads lie outside the width of each spring. The same Ø5 follower
    # seats against the upper stop at rest and the stem stop when squeezed.
    cx, cy = rot(-MAX) @ [PX, PY]
    dx = 1.2
    toe = 1.2
    x = PX - dx
    y = PY + sqrt((toe + R) ** 2 - dx**2)
    stop = LineString([(0, -5.85), (4.35, -5.85), (x, y)]).buffer(toe, quad_segs=24)
    stop = stop | scale(stop, xfact=-1, origin=(0, 0))
    lower = box(-(cx - R), cy - 2.3, cx - R, cy + 2.3).buffer(-1.35).buffer(1.35)
    for z in [-4.9, 3.25]:
        frame += prism(stop | lower, 1.65, z)
    return frame


def strip(points, side):
    # Separate vertices along each edge so that normals follow the leaf arc.
    dp = np.gradient(points, axis=0)
    dp = dp / np.linalg.norm(dp, axis=1)[:, None]
    dp[0] = [sin(radians(leaf.ANGLE)), cos(radians(leaf.ANGLE))]
    n = np.column_stack((dp[:, 1], -dp[:, 0]))
    xyz = []
    tri = []
    for i in range(len(points)):
        for sign, z in [(-1, -1), (1, -1), (1, 1), (-1, 1)]:
            x, y = points[i] + sign * leaf.THICK / 2 * n[i]
            xyz.append([side * x, y, z * leaf.WIDTH / 2])
        if not i:
            continue
        for k in range(4):
            a, b = 4 * i - 4 + k, 4 * i - 4 + (k + 1) % 4
            tri.extend([[a, b, b + 4], [a, b + 4, a + 4]])
    l = len(xyz) - 4
    tri.extend([[0, 2, 1], [0, 3, 2], [l, l + 1, l + 2], [l, l + 2, l + 3]])
    m = tm.Trimesh(xyz, tri, process=False)
    if m.volume < 0:
        m.invert()
    assert m.is_volume and m.body_count == 1
    return m


def solids():
    components = {"Block": frame(), **pivot.hardware()}
    rocker = right_rocker()
    # Keep the part order stable for the GLB and the viewer's selection IDs.
    for typ, sign, z in [("Outer", -1, Z_OUT), ("Inner", 1, Z_IN)]:
        arm = prism(scale(rocker, xfact=sign, origin=(0, 0)), pivot.FAN, z)
        components[typ + " R"] = arm
        components[typ + " L"] = arm.mirror((0, 0, 1))
    for sign, z in [(1, Z_IN), (-1, Z_OUT)]:
        follower = crosspiece(z, circle(2 * R, PX, PY), key(PIN, PX, PY))
        grip = crosspiece(z, translate(PAD, GX, GY), key(1.61, GX, GY))
        for tag, bar in [("Follower", follower), ("Button", grip)]:
            components[tag + (" R" if sign == 1 else " L")] = (
                bar if sign == 1 else bar.mirror((1, 0, 0))
            )
    return components


def pose(key, solid, right, left):
    if key.startswith("Inner") or key in ("Button R", "Follower R"):
        return solid.rotate((0, 0, -right))
    if key.startswith("Outer") or key in ("Button L", "Follower L"):
        return solid.rotate((0, 0, left))
    return solid


def finish_tree(tree):
    # This static mesh uses only scalar indices and vec3 positions and normals.
    for accessor in tree["accessors"]:
        view = tree["bufferViews"][accessor["bufferView"]]
        view["target"] = 34963 if accessor["type"] == "SCALAR" else 34962
    # glTF stores linear RGB factors. Decode the artist's display colors once.
    for mat in tree["materials"]:
        pbr = mat["pbrMetallicRoughness"]
        rgb = np.array(pbr["baseColorFactor"][:3])
        linear = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
        pbr["baseColorFactor"] = [*linear.round(8).tolist(), 1.0]


def export(groups, destination):
    original = {k: mesh_of(v) for k, v in groups.items()}
    for tag, sign in [("R", 1), ("L", -1)]:
        original["Spring " + tag] = strip(leaf.profile(0), sign)
    scene = tm.Scene(base_frame="Poppy squeeze")
    for key, mesh in original.items():
        role, _, side = key.partition(" ")
        label, col, metal, rough = FINISH[role]
        name = label + {"": "", "R": " - right", "L": " - left"}[side]
        view = tm.graph.smooth_shade(mesh, np.radians(31), facet_minarea=None)
        view.metadata.clear()
        view.apply_scale(0.001)
        view.visual = tm.visual.TextureVisuals(
            material=tm.visual.material.PBRMaterial(
                name=label,
                baseColorFactor=list(bytes.fromhex(col)) + [255],
                metallicFactor=metal,
                roughnessFactor=rough,
            )
        )
        scene.add_geometry(view, node_name=name, geom_name=name)

    def finish(tree):
        finish_tree(tree)
        tree["scenes"][0]["name"] = "Poppy | Square squeeze mechanism"
        tree["scenes"][0]["extras"] = {
            "use": "Bench fit only. No climbing or load support.",
            "configuration": "Open stop. Spring leaves are display regions of the frame. No physical test.",
            "axes": "Y up, Z along the pivot, nut slots face +X",
        }

    destination.write_bytes(
        tm.exchange.gltf.export_glb(
            scene, include_normals=True, tree_postprocessor=finish
        )
    )
    reload = tm.load_scene(destination, process=False)
    assert len(reload.geometry) == 17
    assert np.allclose(reload.extents * 1000, [SIDE, SIDE, pivot.WIDTH], atol=0.01)
    print(
        "Body dimensions XYZ",
        reload.extents * 1000,
        "GLB bytes",
        destination.stat().st_size,
    )
