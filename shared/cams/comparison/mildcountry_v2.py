"""Assemble the current silver-wire study and the original V2 cord kits."""

from importlib import import_module

import numpy as np
import trimesh

from cams.MildcountryV2.src import model as cord
from cams.MildcountryV2.src.appearance import CORD, SILVER, painted_part, strand

# The study lives with its assembly instructions in a hyphenated directory.
wire = import_module("cams.MildcountryV2.docs.metal-study.mechanism")
# Both designs use the midpoint between axles, with the axles parallel to Z.
# Turn V2 around Y to face its lettering and outer lobes the same way as the Friend.
FACE_FRIEND = np.diag([-1.0, 1.0, -1.0, 1.0])


def build(number, *, silver_wire=True):
    design = wire if silver_wire else cord
    spec = cord.SIZES[number]
    scene = trimesh.Scene()

    def add(name, mesh, color, metal=False):
        material = trimesh.visual.material.PBRMaterial(
            baseColorFactor=[*bytes.fromhex(color[1:]), 255],
            metallicFactor=0.52 if metal else 0.18 if color == SILVER else 0.02,
            roughnessFactor=0.36 if metal else 0.59,
        )
        mesh.visual = trimesh.visual.TextureVisuals(material=material)
        scene.add_geometry(mesh, node_name=name, geom_name=name, transform=FACE_FRIEND)

    for part in design.build(number):
        hardware = part.group == "crimp" or part.name.endswith((" screw", " nut"))
        for i, (mesh, color) in enumerate(painted_part(part, part.matrix, spec)):
            add(f"{part.name} / {i}", mesh, color, hardware)

    for name, color, diameter, points in design.lines(number, 0):
        cable = name.endswith(" cord")
        if cable and silver_wire:
            name = name.removesuffix(" cord") + " wire"
        if cable and not silver_wire:
            color = CORD
        add(name, strand(diameter, points), color, cable and silver_wire)
    return scene
