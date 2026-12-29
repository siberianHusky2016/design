"""Set buffer targets and linear material colors for the GLB viewers."""

import numpy as np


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
