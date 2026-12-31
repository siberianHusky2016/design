"""Orthographic Study 12 previews from the CAD meshes, without a ray tracer."""

from pathlib import Path

import numpy as np
from PIL import Image
from scipy.spatial.transform import Rotation

from ... import assembly
from ... import model as colors
from . import body, head, model, protector
from .render import VIEWS
from .specs import STROKE


def _rows(triangles, width, height):
    """Scan horizontal lines between triangle edges, avoiding large bounding grids."""
    x, y = triangles[:, :, :2].transpose(2, 0, 1)
    order = np.argsort(y, axis=1)
    x0, x1, x2 = np.take_along_axis(x, order, axis=1).T
    y0, y1, y2 = np.take_along_axis(y, order, axis=1).T
    start = np.clip(np.ceil(y0), 0, height).astype(int)
    count = np.clip(np.ceil(y2), 0, height).astype(int) - start
    face = np.repeat(np.arange(len(count)), count)
    row = np.arange(len(face)) + (start + count - count.cumsum())[face]

    def edge(a, b, c, d):
        dy = d - b
        slope = np.divide(c - a, dy, out=np.zeros_like(dy), where=dy != 0)
        return a[face] + slope[face] * (row - b[face])

    left = edge(x0, y0, x2, y2)
    right = np.where(row < y1[face], edge(x0, y0, x1, y1), edge(x1, y1, x2, y2))
    first = np.clip(np.ceil(np.minimum(left, right)), 0, width).astype(int)
    last = np.clip(np.ceil(np.maximum(left, right)), 0, width).astype(int)
    valid = last > first
    return face[valid], row[valid], first[valid], (last - first)[valid]


def _raster(triangles, normals, width, height, scale):
    """Resolve visibility at pixel centers by interpolating each surface plane."""
    xy = triangles[:, :, :2] * [scale, -scale] + [(width - 1) / 2, (height - 1) / 2]
    faces, row, first, count = _rows(xy, width, height)
    depth = np.full(width * height, -1.0e5, dtype=np.float32)
    visible = np.full(width * height, -1, dtype=np.int32)
    dx = -normals[:, 0] / (normals[:, 2] * scale)
    dy = normals[:, 1] / (normals[:, 2] * scale)
    z0 = triangles[:, 0, 2] - dx * xy[:, 0, 0] - dy * xy[:, 0, 1]
    # Limit peak memory even for densely overlapping exploded projections.
    ends = count.cumsum()
    start = 0
    while start < len(count):
        stop = 1 + np.searchsorted(ends, ends[start] + 350_000)
        span = slice(start, stop)
        n = count[span]
        index = np.repeat(np.arange(len(n)), n)
        x = np.arange(len(index)) + (first[span] + n - n.cumsum())[index]
        y = row[span][index]
        ids = faces[span][index]
        pixels = y * width + x
        z = (z0[ids] + dx[ids] * x + dy[ids] * y).astype(np.float32)
        np.maximum.at(depth, pixels, z)
        hit = depth[pixels] == z
        visible[pixels[hit]] = ids[hit]
        start = stop
    return depth.reshape(height, width), visible.reshape(height, width)


def _light(normals, base):
    key = normals @ [-0.42, 0.62, 0.66]
    fill = normals @ [0.8, 0.05, 0.59]
    diffuse = 0.50 + 0.52 * np.maximum(key, 0) + 0.12 * np.maximum(fill, 0)
    rim = (1 - normals[:, 2]) ** 2
    specular = np.maximum(normals @ [-0.23, 0.34, 0.91], 0) ** 25
    return base * diffuse[:, None] + (13 * rim + 24 * specular)[:, None]


def _image(parts, field, high, rotation, offset, width=900):
    # Render twice the requested resolution to resolve the fine cables and slots.
    scale = 2 * width / field
    height = round(width * high / field)
    rot = Rotation.from_euler("yxz", rotation, degrees=True).as_matrix()
    geometry = []
    palette = []
    for solid, color in parts:
        if hasattr(solid, "to_mesh64"):
            data = solid.to_mesh64()
            triangles = data.vert_properties[:, :3][data.tri_verts]
        else:
            triangles = solid.triangles
        geometry.append((triangles + offset) @ rot.T)
        palette.append(
            np.broadcast_to(list(bytes.fromhex(color.lstrip("#"))), (len(triangles), 3))
        )
    triangles = np.concatenate(geometry)
    normals = np.cross(
        triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0]
    )
    extents = np.array([field, high]) / 2
    visible = (
        (normals[:, 2] > 1e-10)
        & np.all(triangles[:, :, :2].min(1) < extents, axis=1)
        & np.all(triangles[:, :, :2].max(1) > -extents, axis=1)
    )
    triangles, normals = triangles[visible], normals[visible]
    normals /= np.linalg.norm(normals, axis=1)[:, None]
    rgb = _light(normals, np.concatenate(palette)[visible])
    depth, face = _raster(triangles, normals, 2 * width, 2 * height, scale)
    mask = face >= 0
    assert mask.any()
    # Darken recessed edges and spaces between parts using nearby depth samples.
    shade = np.ones_like(depth)
    for radius in (2, max(4, round(scale * 0.55))):
        for axis in (0, 1):
            # Crop each pair of sample views so opposite image edges never
            # cast an artificial shadow on one another in tightly cropped views.
            d = depth.swapaxes(0, axis)
            exposure = shade.swapaxes(0, axis)
            rise = d[radius:] - d[:-radius]
            threshold = 1.25 * radius / scale
            exposure[:-radius] -= 0.055 * (rise > threshold)
            exposure[radius:] -= 0.055 * (rise < -threshold)
    rgba = np.zeros((*depth.shape, 4), dtype=np.uint8)
    rgba[mask, :3] = np.clip(rgb[face[mask]] * shade[mask, None] + 0.5, 0, 255)
    rgba[mask, 3] = 255
    return Image.fromarray(rgba).resize((width, height), Image.Resampling.LANCZOS)


def _save(folder, name, image):
    folder.mkdir(parents=True, exist_ok=True)
    image.save(folder / (name + ".webp"), quality=94, method=4)


def _details(folder):
    # Match the three inspection colors and camera poses in render.detail.
    stop = [
        (body.loop(), "176f79"),
        (body.rail(), colors.WHITE),
        (protector.trigger().translate((0, -STROKE, 0)), "38495e"),
    ]
    stop.extend(
        (p.geom, "d37a21") for p in head.build(1.0)[0] if p.label == "16_splice"
    )
    for name, parts, center, field, yaw, pitch in (
        ("cuffs", [(protector.sleeve(), "37465c")], 49.3, 51, -65, -8),
        ("rest", [(body.loop(), "33475e")], body.REST, 57, -54, -37),
        ("stop", stop, body.CONTACT - 0.5, 35, -51, -12),
    ):
        _save(
            folder,
            name,
            _image(parts, field, field * 0.69, (yaw, pitch, 90), (0, center, 0)),
        )


def _pair(items):
    parts = [(body.frame().trim_by_plane((0, 1, 0), -16), "dde6f0")]
    for item in items:
        if item.side != 1 or item.label[:2] not in ("06", "08", "11"):
            continue
        offset = {6: 7.0 if item.sign < 0 else 35.5, 8: 21.3, 11: 43.0}[
            int(item.label[:2])
        ]
        parts.append((item.geom.translate((0, 0, offset)), item.color))
    assert len(parts) == 6
    return _image(parts, 85, 40, (66, 9, 0), (0, 0.5, -34.5))


def family(output, specs):
    """Render the common details once and each color's assembled and exploded head."""
    output = Path(output)
    shared = output / "shared" / "art"
    _details(shared)
    for i, spec in enumerate(specs):
        target = output / spec.key / "art"
        items, paths = model.build(spec=spec)
        parts = [(part.geom, part.color) for part in items]
        parts.extend((assembly.tubing(path), colors.STEEL) for path in paths.values())
        for key in ("whole", "head", "guide", "loop") if i == 0 else ("whole", "head"):
            center, field, high, yaw, pitch, roll = VIEWS[key]
            image = _image(parts, field, high, (yaw, pitch, roll), (0, center, 0))
            _save(shared if key in ("guide", "loop") else target, key + "-open", image)
        _save(target, "pair", _pair(items))
        print(f"Previewed {spec.label} {spec.size}", flush=True)
