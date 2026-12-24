"""Build the offline appearance comparison. Never regenerate the commercial references."""

import base64
import gzip
import hashlib
import io
import json
from pathlib import Path

import numpy as np
import trimesh
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

from shared.cams import model
from shared.cams.paths import ROOT, SHARED
from shared.cams.update_viewer import button_faces, cheek_faces

HERE = Path(__file__).resolve().parent
REFS = ROOT / "references/cams"
OUT = SHARED / "docs/comparison.html"


def b64(data):
    return base64.b64encode(data).decode("ascii")


def crease_indices(mesh):
    """Connect corners across smooth edges only. Keep bore rims and flats crisp."""
    neighbors = mesh.face_adjacency
    if not len(neighbors):
        return np.arange(len(mesh.vertices)), mesh.faces
    mask = mesh.face_adjacency_angles < np.deg2rad(35)
    # Each edge connects two corners on each of its two adjacent faces.
    pair = neighbors[mask]
    ends = mesh.face_adjacency_edges[mask]
    corners = mesh.faces[pair]
    which = (corners[:, :, :, None] == ends[:, None, None, :]).argmax(axis=2)
    a, b = (pair[:, :, None] * 3 + which).transpose(1, 0, 2).reshape(2, -1)
    size = mesh.faces.size
    graph = coo_matrix((np.ones(len(a), dtype=np.int8), (a, b)), shape=(size, size))
    count, labels = connected_components(graph, directed=False)
    vertices = np.empty(count, dtype=np.int64)
    vertices[labels] = mesh.faces.ravel()
    return vertices, labels.reshape((-1, 3))


class Geometry:
    """Deduplicate repeated print parts, including mirrored instances."""

    def __init__(self):
        self.cache = {}
        self.buffers = []
        self.textures = []

    def shape(self, mesh, uv=None):
        key = (
            hashlib.sha256(mesh.vertices.tobytes() + mesh.faces.tobytes()).digest(),
            None if uv is None else uv.tobytes(),
        )
        if key not in self.cache:
            lookup, cells = crease_indices(mesh)
            # 0.01 mm resolution. Reference source files keep their full precision.
            points = np.rint(mesh.vertices[lookup] * 100)
            if not np.isfinite(points).all() or np.abs(points).max() > 32767:
                raise ValueError(f"Outside the comparison coordinate range: {mesh.bounds}")
            raw = points.astype("<i2").tobytes()
            if uv is not None:
                raw += np.asarray(uv[lookup], dtype="<f4").tobytes()
            raw += cells.astype("<u2" if len(points) < 65536 else "<u4").tobytes()
            self.cache[key] = len(self.buffers)
            self.buffers.append([len(points), uv is not None, b64(raw)])
        return self.cache[key]

    def material(self, mesh):
        mat = getattr(mesh.visual, "material", None)
        tex = getattr(mat, "baseColorTexture", None)
        color = getattr(mat, "baseColorFactor", None)
        if color is None:
            color = [255] * 3 if tex is not None else mesh.visual.main_color[:3]
        rgb = "#" + bytes(np.asarray(color[:3], dtype="u1")).hex()
        metal = getattr(mat, "metallicFactor", None)
        rough = getattr(mat, "roughnessFactor", None)
        style = [rgb, 0.02 if metal is None else metal, 0.6 if rough is None else rough]
        if tex is not None:
            buf = io.BytesIO()
            tex.save(buf, format="PNG")
            url = "data:image/png;base64," + b64(buf.getvalue())
            if url not in self.textures:
                self.textures.append(url)
            style.append(self.textures.index(url))
        return style

    def scene(self, scene, unit=1):
        parts = []
        for node in sorted(scene.graph.nodes_geometry):
            matrix, name = scene.graph[node]
            mesh = scene.geometry[name]
            style = self.material(mesh)
            uv = mesh.visual.uv if len(style) > 3 else None
            # The asset is in glTF meters, the CAD adapters use millimeters.
            if unit != 1:
                mesh = mesh.copy().apply_scale(unit)
                matrix = matrix.copy()
                matrix[:3, 3] *= unit
            parts.append([node, self.shape(mesh, uv), matrix.ravel().tolist(), style])
        return parts

    def toytem(self, number):
        spec = model.SIZES[number]
        parts = []
        for item in model.build(True, returns="bands", spec=spec):
            mesh = model.mesh_of(item.solid)
            matrix = item.matrix.ravel().tolist()
            parts.append([item.name, self.shape(mesh), matrix, [item.color, 0.015, 0.61]])
            # Painted detail uses the existing engraving floors and is optional.
            paint = []
            if item.name == "Front cheek":
                paint = [cheek_faces(mesh, 0.6)]
            elif item.name == "Front bar button":
                paint = button_faces(mesh)
            for indices, tint in zip(paint, (model.WHITE, spec.color)):
                ids = np.frombuffer(base64.b64decode(indices), dtype="<u4")
                detail = mesh.submesh([ids], append=True)
                parts.append(["Paint " + item.name, self.shape(detail), matrix, [tint, 0, 0.5]])
        return parts


def reference(path, digest):
    data = (REFS / path).read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"{path} changed. Review the reference before updating its checksum.")
    return trimesh.load_scene(io.BytesIO(data), file_type="glb", process=False)


def render(pairs, geo):
    # Keep the same licensed Three.js runtime and decorative Toytem ribbon as the workshop.
    viewer = (SHARED / "docs/assembly.html").read_text()
    library = viewer[
        viewer.index("<!--\nThe MIT License") : viewer.index("<script>window.partsData=")
    ]
    ribbon = viewer.split("<script>window.slingMesh=", 1)[1].split("</script>", 1)[0]
    payload = {"pairs": pairs, "shapes": geo.buffers, "textures": geo.textures}
    data = json.dumps(payload, separators=(",", ":")).encode()
    template = (HERE / "viewer.html").read_text()
    return (
        template.replace("<!-- THREE -->", library)
        .replace("/* RIBBON */", ribbon)
        .replace("/* VIEWER */", (HERE / "viewer.js").read_text())
        .replace("__PAYLOAD__", b64(gzip.compress(data, compresslevel=6, mtime=0)))
    )


def build():
    from . import mildcountry_v2

    geo = Geometry()
    pairs = {}
    for family, meta in json.loads((REFS / "commercial.json").read_text()).items():
        scene = reference(meta["asset"], meta["sha256"])
        pair = dict(meta, ref=geo.scene(scene, unit=1000))
        photo = REFS / meta["photo"]
        mime = "png" if photo.suffix == ".png" else "jpeg"
        pair["photo"] = f"data:image/{mime};base64," + b64(photo.read_bytes())
        if family == "friend":
            pair["prints"] = {i: geo.scene(mildcountry_v2.build(i)) for i in (1, 2, 3)}
            pair["cordPrints"] = {
                i: geo.scene(mildcountry_v2.build(i, silver_wire=False)) for i in (1, 2, 3)
            }
        else:
            pair["prints"] = {i: geo.toytem(i) for i in (1, 2, 3)}
        pairs[family] = pair
    return render(pairs, geo)


if __name__ == "__main__":
    OUT.write_text(build())
    print(f"{OUT.relative_to(ROOT)} · {OUT.stat().st_size / 1e6:.1f} MB")
