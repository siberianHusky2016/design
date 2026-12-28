"""Alpine No. 2, a one-third display study of the local Friend #2 reference.

Y points toward the head and Z follows the two axles. Model dimensions are in
mm. GLBs use metres. The metal ring remains full size. The display geometry
includes overlapping films, cable strands and hardware, unsuitable for slicing.
"""

from math import pi
from pathlib import Path

import manifold3d as md
import numpy as np
import trimesh as tm
from matplotlib.font_manager import FontProperties
from matplotlib.textpath import TextPath
from shapely import LineString, Polygon

from design.core.geometry import mesh, prism

HERE = Path(__file__).resolve().parent
STUDY = HERE.parents[3] / "references/cams/WildCountry/Friend-2.glb"
SCALE = 1 / 3
AXLE = 8.3 * SCALE
ANGLE = 40
RING_CENTER = -61.90
MAJOR = 9.45
WIRE = 0.55
GLB = HERE / "Alpine.glb"
# sRGB, metalness and roughness
FINISH = {
    "Gold": ("EDAA20", 0.58, 0.33),
    "Inner lobe": ("383F47", 0.58, 0.31),
    "Rim": ("D1D6D9", 0.68, 0.32),
    "Machined": ("C4CBD1", 0.63, 0.30),
    "Dark steel": ("515C68", 0.55, 0.35),
    "Steel": ("8C99A3", 0.64, 0.34),
    "Cable": ("BDC4C9", 0.53, 0.36),
    "Grip": ("23272B", 0.02, 0.50),
    "Polymer": ("2C3136", 0.02, 0.45),
    "Rubber": ("131619", 0.015, 0.63),
    "Sleeve": ("42474B", 0.04, 0.50),
    "Ink": ("ECECE5", 0.12, 0.4),
    "Keyring": ("B2BCC5", 0.75, 0.24),
    "Index": ("EBA819", 0.41, 0.38),
}


def solid(m):
    m = m.copy()
    m.merge_vertices(merge_tex=True, merge_norm=True)
    result = md.Manifold(
        md.Mesh(np.asarray(m.vertices, np.float32), np.array(m.faces, np.uint32))
    )
    assert result.status() == md.Error.NoError
    return result


def material(label):
    color, metal, rough = FINISH[label]
    return tm.visual.material.PBRMaterial(
        name=label,
        baseColorFactor=list(bytes.fromhex(color)) + [255],
        metallicFactor=metal,
        roughnessFactor=rough,
    )


def ring():
    # The top of the ring crosses the inside of the cable eye twice. Both
    # split ends sit at the bottom, clear of the eye. The offset per turn
    # leaves daylight between the two turns in the inspection model.
    a = np.linspace(-pi * 0.46, pi * 3.46, 251)
    t = np.arange(20) * pi / 10
    r = MAJOR + WIRE * np.cos(t)
    xyz = np.stack(
        (
            np.outer(np.cos(a), r),
            RING_CENTER + np.outer(np.sin(a), r),
            (a[:, None] - a.mean()) * 1.16 / (2 * pi) + WIRE * np.sin(t),
        ),
        axis=2,
    )
    h = len(t)
    i = np.arange(h * (len(a) - 1)).reshape(-1, h)
    j = np.roll(i, -1, axis=1)
    k = np.arange(1, h - 1)
    tris = np.vstack(
        (
            np.stack([i, j, j + h], axis=2).reshape(-1, 3),
            np.stack([j + h, i + h, i], axis=2).reshape(-1, 3),
            np.c_[0 * k, k + 1, k],
            np.c_[0 * k, k, k + 1] + (len(a) - 1) * h,
        )
    )
    m = tm.Trimesh(xyz.reshape(-1, 3), tris, process=False)
    if m.volume < 0:
        m.invert()
    assert m.is_volume
    return tm.graph.smooth_shade(m, np.pi / 4, facet_minarea=None)


def wordmark():
    # Wrap a restrained index on both sides of the sheath, below the trigger.
    text = TextPath(
        (0, 0),
        "ALPINE",
        size=1,
        prop=FontProperties(family="DejaVu Sans", weight="bold"),
    )
    bb = text.get_extents()
    outline = Polygon()
    for contour in text.to_polygons():
        uv = (contour - (bb.max + bb.min) / 2) * [5.92 / bb.width, 0.92 / bb.height]
        outline = outline.symmetric_difference(Polygon(uv).buffer(0))
    g = mesh(prism(outline, 0.035, 0)).subdivide().subdivide()
    x, y, z = g.vertices.T.copy()
    radius = 3.95 * SCALE + z + 0.009
    g.vertices = np.column_stack(
        [radius * np.cos(y / 1.32), x - 24.0, radius * np.sin(y / 1.32)]
    )
    if g.volume < 0:
        g.invert()
    return tm.util.concatenate(
        [g, g.copy().apply_transform(tm.transformations.rotation_matrix(pi, [0, 1, 0]))]
    )


def relieved(m, side):
    # The original study was a still. Give the opposite axle room to travel
    # through the lobe window in the illustrated trigger stroke.
    theta = np.linspace(0, np.deg2rad(ANGLE), 65)
    path = np.c_[side * AXLE * (1 - 2 * np.cos(theta)), 2 * AXLE * np.sin(theta)]
    cutter = prism(LineString(path).buffer(1.047, quad_segs=12), 24, -12)
    result = solid(m) - cutter
    assert len(result.decompose()) == 2
    return tm.graph.smooth_shade(mesh(result), 0.69, facet_minarea=None)


def build():
    source = tm.load_scene(STUDY, process=False)
    parts = {}
    for name, part in source.geometry.items():
        if name.startswith("Sling"):
            continue
        label, finish = name.split(" - ", 1)
        # The reference yoke includes two zero-area cap triangles. Omit those faces.
        m = part.copy().apply_scale(1000 * SCALE)
        if label == "Head yoke":
            m.update_faces(m.area_faces > 1.0e-14)
            m.remove_unreferenced_vertices()
        if label == "Stem lettering":
            m = m.submesh([m.triangles_center[:, 1] < -30], append=True)
            label = "Size index"
        if label in ("Inner lobe webs", "Outer lobe webs"):
            m = relieved(m, 1 if label.startswith("Outer") else -1)
        parts[(label, finish)] = m
    parts["Alpine mark", "Ink"] = wordmark()
    parts["Boot index", "Index"] = (
        tm.creation.annulus(r_min=1.62, r_max=1.74, height=0.36, sections=56)
        .apply_transform(tm.transformations.rotation_matrix(pi / 2, [1, 0, 0]))
        .apply_translation([0, -13.92, 0])
    )
    parts["Split ring", "Keyring"] = ring()
    return parts


def measure(parts):
    boxes = np.array(
        [m.bounds for (name, _), m in parts.items() if name != "Split ring"]
    )
    dims = boxes[:, 1].max(axis=0) - boxes[:, 0].min(axis=0)
    assert np.allclose(dims, [20.77, 64.45, 18.67], atol=0.014)
    loop = solid(parts["Split ring", "Keyring"])
    gaps = [
        loop.min_gap(solid(m), 3.0)
        for (name, _), m in parts.items()
        if name.startswith("Thumb cable") or name == "Thumb loop core"
    ]
    print("Body dimensions (mm)", dims.round(4), "ring gap", min(gaps))
    assert min(gaps) > 0.10


def export(parts, path=GLB):
    scene = tm.Scene(base_frame="Alpine 02")
    for (label, mat), part in parts.items():
        g = part.copy()
        g.metadata.clear()
        g.apply_scale(0.001)
        g.visual = tm.visual.TextureVisuals(material=material(mat))
        name = label + " - " + mat
        scene.add_geometry(g, geom_name=name, node_name=name)

    def finish(doc):
        for a in doc["accessors"]:
            doc["bufferViews"][a["bufferView"]]["target"] = (
                34963 if a["type"] == "SCALAR" else 34962
            )
        for m in doc["materials"]:
            p = m["pbrMetallicRoughness"]
            rgb = np.array(p["baseColorFactor"][:3])
            p["baseColorFactor"] = [
                *np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
                .round(8)
                .tolist(),
                1.0,
            ]
        doc["scenes"][0]["extras"] = {
            "use": "Keychain display study only. No climbing or load support.",
            "scale": "Body 1:3 from the local Friend #2 visual study, split ring 1:1.",
        }

    path.write_bytes(
        tm.exchange.gltf.export_glb(
            scene, include_normals=True, tree_postprocessor=finish
        )
    )
    print(
        path.name,
        len(scene.geometry),
        "groups",
        sum(len(m.faces) for m in scene.geometry.values()),
        "triangles",
        path.stat().st_size,
        "bytes",
    )


if __name__ == "__main__":
    parts = build()
    measure(parts)
    export(parts)
