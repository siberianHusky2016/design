"""Export the photo study and the three-color keychain in glTF metres."""

from io import BytesIO

import numpy as np
import trimesh as tm

# metallic, roughness. Separate finishes keep the satin plate, spun heads and
# molded grip distinct under an environment map in a GLB viewer.
FINISH = {
    "anodized": (0.59, 0.31),
    "steel": (0.87, 0.25),
    "plastic": (0.02, 0.53),
    "metal": (0.72, 0.39),
    "ink": (0.06, 0.56),
}


def reference_glb(output, records):
    assert all(p["group"] == "reference" for p in records)
    _write_glb(
        output / "Reference.glb",
        records,
        "GRIGRI D014BA02 • visual study",
        [30.0, 51.5, 22.0],
        {
            "description": "Photo-based exterior study of the blue GRIGRI. Approximate geometry for visual comparison only.",
            "reference": "Petzl D014BA02 and Vertical Museum specimen 2743",
            "units": "metres",
            "use": "No fabrication, belaying or load support.",
        },
    )


def miniature_glb(output, records):
    """Export only the fused print volumes. The split ring is separate hardware."""
    assert len(records) == 3 and all(p["group"] == "mini" for p in records)
    bounds = np.array([p["mesh"].bounds for p in records])
    center = (bounds[:, 0].min(0) + bounds[:, 1].max(0)) / 2
    _write_glb(
        output / "Mini-projecting.glb",
        records,
        "GRIGRI Mini",
        center,
        {
            "description": "Decorative one-piece GRIGRI Mini keychain. Separate split ring omitted.",
            "units": "metres",
            "use": "Never use for climbing or load support.",
        },
    )


def _write_glb(path, records, frame, center, extras):
    scene = tm.Scene(base_frame=frame)
    for part in records:
        name = part["name"]
        material = part.get("material", "plastic")
        metallic, roughness = FINISH[material]
        shade = tm.graph.smooth_shade(
            part["mesh"], angle=np.deg2rad(32), facet_minarea=None
        )
        shade.remove_unreferenced_vertices()
        shade.metadata.clear()
        # glTF distances are metres. +Y stays up. Center the model on all axes.
        shade.apply_translation(-np.asarray(center))
        shade.apply_scale(0.001)
        assert (
            np.isfinite(shade.vertices).all()
            and np.isfinite(shade.vertex_normals).all()
        )
        if np.min(np.linalg.norm(shade.vertex_normals, axis=1)) < 0.5:
            # A degenerate boundary facet can leave a vertex without a normal.
            # Use the closest non-degenerate neighbor of the same surface.
            from scipy.spatial import cKDTree

            n = shade.vertex_normals.copy()
            valid = np.linalg.norm(n, axis=1) > 0.5
            indices = cKDTree(shade.vertices[valid]).query(shade.vertices[~valid])[1]
            n[~valid] = n[valid][indices]
            shade.vertex_normals = n
        shade.visual = tm.visual.TextureVisuals(
            material=tm.visual.material.PBRMaterial(
                name=material + " " + part["color"],
                baseColorFactor=[*bytes.fromhex(part["color"][1:]), 255],
                metallicFactor=metallic,
                roughnessFactor=roughness,
                doubleSided=not shade.is_watertight,
            )
        )
        scene.add_geometry(shade, geom_name=name, node_name=name)

    def finish(doc):
        for a in doc["accessors"]:
            doc["bufferViews"][a["bufferView"]]["target"] = (
                34963 if a["type"] == "SCALAR" else 34962
            )
        for material in doc["materials"]:
            pbr = material["pbrMetallicRoughness"]
            srgb = np.array(pbr["baseColorFactor"][:3])
            linear = np.where(
                srgb <= 0.04045, srgb / 12.92, ((srgb + 0.055) / 1.055) ** 2.4
            )
            pbr["baseColorFactor"] = [*linear.tolist(), 1.0]
        doc["scenes"][0]["extras"] = extras

    data = tm.exchange.gltf.export_glb(
        scene, include_normals=True, tree_postprocessor=finish
    )
    restored = tm.load_scene(BytesIO(data), file_type="glb", process=False)
    np.testing.assert_allclose(restored.bounds, scene.bounds, atol=1.0e-7)
    assert len(restored.geometry) == len(records)
    print(f"{path.name} · {len(records)} components · {1000 * restored.extents} mm")
    path.write_bytes(data)
