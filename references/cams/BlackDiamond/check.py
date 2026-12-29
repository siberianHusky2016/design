"""Read the exported Z4 study independently of model.py. No files are written.

The photo check compares vertical landmarks only. The two anchors set the
scale, so neither contributes to the residuals. Perspective, camera tilt,
flexible webbing and partly hidden edges limit the comparison. These image
differences do not measure manufacturing accuracy, fit, travel or strength.
"""

from pathlib import Path

import numpy as np
import trimesh

MODEL = Path(__file__).with_name("Z4-0.3.glb")
# Pixels in photos/Z4-0.3.jpg, rotated 180 degrees to put the head at the top.
AXLE_PX, SLING_PX = 222, 2658
PX_PER_MM = (SLING_PX - AXLE_PX) / 272.0


def read_meshes():
    scene = trimesh.load_scene(MODEL, process=False)
    meshes = {}
    for node in scene.graph.nodes_geometry:
        transform, name = scene.graph[node]
        mesh = scene.geometry[name].copy().apply_transform(transform).apply_scale(1000)
        if not len(mesh.faces) or not np.isfinite(mesh.vertices).all():
            raise ValueError(f"Empty or invalid mesh in {node}")
        meshes[node] = mesh

    required = {
        "Axle pins",
        "Axle end plates",
        "Axle rivet heads",
        "Torsion springs",
        "Swaged stem head",
        "Wire hooks",
        "Lead ferrules",
        "Four operating cables",
        "Cable returns",
        "Twisted stem cables",
        "Cable guide flange",
        "Cable guide skirt",
        "RigidFlex slotted sleeve",
        "Trigger finger bar",
        "Trigger raised dots",
        "Thumb ferrule",
        "Thumb fork",
        "Thumb ridges",
        "Thumb size .3",
        "Thumb loop jacket",
        "Thumb loop strands",
        "Sling checked Dynex",
        "Sling stitch rows",
    }
    lobes = [f"Lobe {side} {lane}" for side in ("front", "back") for lane in ("inner", "outer")]
    required.update(lobes)
    required.update(name + " tread" for name in lobes)
    if missing := required.difference(meshes):
        raise ValueError(f"Missing features: {sorted(missing)}")
    weave = meshes["Sling checked Dynex"].visual
    if weave.material.baseColorTexture is None or not np.isfinite(weave.uv).all():
        raise ValueError("Missing or invalid checked sling texture")
    print(f"{len(meshes)} mesh nodes, {sum(len(m.faces) for m in meshes.values()):,} triangles")
    return meshes, lobes


def main():
    meshes, lobes = read_meshes()
    axle = meshes["Axle pins"].bounds[:, 1].mean()

    def reach(name):
        # The stem points down the negative Y axis. Return near and far edges.
        return axle - meshes[name].bounds[::-1, 1]

    trigger = reach("Trigger finger bar").mean()
    thumb = reach("Thumb ridges")[1]
    loop = reach("Thumb loop jacket")[1]
    sling = reach("Sling checked Dynex")[1]
    treads = np.vstack([meshes[name + " tread"].bounds for name in lobes])
    # Compare the exported mesh against fixed reference values, independent
    # of the generator. The small allowance covers mesh sampling and rounding.
    checks = {
        "Released contact span": (np.ptp(treads[:, 0]), 22.6),
        "Outside of axle heads": (meshes["Axle rivet heads"].extents[2], 30.7),
        "Trigger width": (meshes["Trigger finger bar"].extents[2], 48),
        "Axle to thumb loop": (loop, 186),
        "Axle to sling end": (sling, 272),
        "Sling extension past loop": (sling - loop, 86),
    }
    checks.update({name + " body width": (meshes[name].extents[2], 4.7) for name in lobes})
    for name, (actual, expected) in checks.items():
        print(f"{name:<32} {actual:7.3f} mm")
        np.testing.assert_allclose(actual, expected, atol=0.005, rtol=0, err_msg=name)

    # The rounded finger bar and ribbed thumb rest have no single contact plane.
    # Compare the envelope midpoint and rib tips at the source's whole-mm precision.
    print(f"Axle to trigger midpoint {trigger:.2f} mm, to thumb ridges {thumb:.2f} mm")
    np.testing.assert_array_equal(np.rint([trigger, thumb - trigger, loop - thumb]), [70, 67, 49])

    # Hand-read rows. Average the sloped guide edge and use the midpoint of
    # the full grip silhouette. Infer the loop bottom behind the folded sling.
    landmarks = [
        ("Guide leading edge", reach("Cable guide flange")[0], 429),
        ("Sleeve bottom", reach("RigidFlex slotted sleeve")[1], 794),
        ("Trigger envelope midpoint", trigger, (794 + 895) / 2),
        ("Thumb ferrule start", reach("Thumb ferrule")[0], 1095),
        ("Loop bottom (partly hidden)", loop, 1873),
    ]
    print(f"\nUpright photo Y, axle {AXLE_PX} px, sling end {SLING_PX} px, {PX_PER_MM:.3f} px/mm")
    print(f"{'Landmark':<29} {'Photo px':>9} {'Model px':>9} {'Model − photo px':>17}")
    for name, mm, observed in landmarks:
        predicted = AXLE_PX + mm * PX_PER_MM
        print(f"{name:<29} {observed:9.1f} {predicted:9.1f} {predicted - observed:+17.1f}")
    print(
        "Positive means lower in the image. Perspective, drape and edge selection affect these rows."
    )


if __name__ == "__main__":
    main()
