"""Rebuild the offline Toytem comparison from the print geometry and assembly viewer."""

import json
from math import radians

from shared.cams import model as m
from shared.cams.paths import SHARED, TOYTEM
from shared.cams.update_viewer import geometry

OUT = TOYTEM / "docs/toytem.html"


def mechanism(spec, shapes):
    parts = []
    for part in m.build(True, returns="bands", spec=spec):
        shape = geometry(part, True)
        parts.append(
            [
                part.name,
                shapes.setdefault(shape, len(shapes)),
                part.matrix.flatten().tolist(),
                part.color,
                part.group,
            ]
        )
    # The working edge includes the small flats and teeth from the printed profile.
    profiles = [list(m.lobe_face(size, spec).exterior.coords) for size in ("large", "small")]
    gap, _ = m.BENCH_GAPS[spec.number]
    stops = m.contact_positions(spec, (gap, gap))
    return {
        "gap": gap,
        "stops": [(d - m.OPEN) / spec.travel for d in stops],
        "number": spec.number,
        "color": spec.color,
        "name": spec.accent,
        "travel": spec.travel,
        "follower": spec.follower,
        "pitch": m.link_pitch(spec),
        "angle": radians(m.angle_at(spec.pull, spec)),
        "profiles": profiles,
        "parts": parts,
    }


def bundle():
    # Reuse the local, licensed Three.js build and UV-mapped decorative ribbon.
    source = (SHARED / "docs/assembly.html").read_text()
    library = source[
        source.index("<!--\nThe MIT License") : source.index("<script>window.partsData=")
    ]
    ribbon = source.split("<script>window.slingMesh=", 1)[1].split("</script>", 1)[0]
    shapes = {}
    kits = [mechanism(spec, shapes) for spec in m.SIZES.values()]
    data = {
        "kits": kits,
        "shapes": list(shapes),
        "eye": m.EYE_X,
        "open": m.OPEN,
        "angle": radians(m.A0),
        "boss": m.SPLIT_BOSS,
    }
    encoded = json.dumps(data, separators=(",", ":"))
    return f"{library}<script>window.slingMesh={ribbon}</script>\n<script>window.camCAD={encoded};</script>"


if __name__ == "__main__":
    before, rest = OUT.read_text().split("<!-- CAD START -->")
    _, after = rest.split("<!-- CAD END -->")
    OUT.write_text(before + "<!-- CAD START -->\n" + bundle() + "\n<!-- CAD END -->" + after)
