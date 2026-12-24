"""Read-only checks for the frozen references, assembly adapters and offline page."""

import base64
import gzip
import json

import numpy as np

from shared.cams.comparison.build import OUT, REFS, build, reference


def unpack(html):
    start = '<script id="assets" type="application/octet-stream">'
    prefix, tail = html.split(start)
    encoded, suffix = tail.split("</script>", 1)
    return prefix, gzip.decompress(base64.b64decode(encoded)), suffix


def verify():
    catalog = json.loads((REFS / "commercial.json").read_text())
    for family, spec in catalog.items():
        scene = reference(spec["asset"], spec["sha256"])
        assert scene.units == "meters"
        assert scene.bounds[0, 1] < 0 < scene.bounds[1, 1]
        assert any(name.startswith("Sling") for name in scene.geometry)
        body = np.array([m.bounds for n, m in scene.geometry.items() if not n.startswith("Sling")])
        span = (body[:, 1, 0].max() - body[:, 0, 0].min()) * 1000
        np.testing.assert_allclose(span, {"friend": 62.3, "totem": 52.2}[family], atol=0.02)
        print(f"{spec['name']} · {len(scene.geometry)} meshes · {span:.1f} mm across open lobes")

    # Compare the decoded data to ignore gzip container differences across platforms.
    page = unpack(OUT.read_text())
    assert page == unpack(build()), "Rebuild the comparison after changes to the kits or viewer."
    data = json.loads(page[1])
    friend = data["pairs"]["friend"]
    assert friend["kit"] == "MildCountry V2" and friend["colors"] == ["Red", "Gold", "Blue"]
    for edition, width in (("prints", 80.0), ("cordPrints", 69.2)):
        assert set(friend[edition]) == {"1", "2", "3"}
        for size, span in enumerate((52.07, 65.22, 84.73), start=1):
            parts = friend[edition][str(size)]
            names = {p[0].split(" / ")[0] for p in parts}
            wire = edition == "prints"
            assert len(names) == (31 if wire else 25)
            assert sum(n.endswith(" crimp") for n in names) == (8 if wire else 0)
            assert sum(n.endswith(" wire" if wire else " cord") for n in names) == 4
            assert sum(n.endswith(" return") for n in names) == 4
            # Check the packed display coordinates, including handedness and units.
            head = []
            for name, shape, matrix, _ in parts:
                if not ("lobe" in name or "fork" in name or name.startswith("Axle")):
                    continue
                count, _, raw = data["shapes"][shape]
                vertices = (
                    np.frombuffer(base64.b64decode(raw), "<i2", count=3 * count).reshape(-1, 3)
                    / 100
                )
                pose = np.reshape(matrix, (4, 4))
                xyz = vertices @ pose[:3, :3].T + pose[:3, 3]
                if "outer lobe" in name:
                    assert xyz[:, 0].min() < -span / 2 + 0.02
                head.append(xyz)
            actual = np.ptp(np.concatenate(head), axis=0)
            np.testing.assert_allclose(actual[[0, 2]], [span, width], atol=0.02)

    for pair in data["pairs"].values():
        assert set(pair["prints"]) == {"1", "2", "3"}
        assert pair["photo"].startswith("data:image/")
        for parts in [pair["ref"], *pair["prints"].values(), *pair.get("cordPrints", {}).values()]:
            for name, shape, matrix, material in parts:
                assert 0 <= shape < len(data["shapes"]), name
                assert len(matrix) == 16 and np.isfinite(matrix).all(), name
                if len(material) > 3:
                    assert material[3] < len(data["textures"]), name
    for count, uv, encoded in data["shapes"]:
        raw = base64.b64decode(encoded)
        offset = count * (14 if uv else 6)
        indices = np.frombuffer(raw, "<u2" if count < 65536 else "<u4", offset=offset)
        assert len(indices) % 3 == 0 and indices.max() < count
    print("All nine print assemblies and the offline viewer match the sources.")


if __name__ == "__main__":
    verify()
