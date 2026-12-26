"""Family-level contracts. Part IDs correspond to the print files, starting at 1."""

from dataclasses import replace

import numpy as np

from design.core.geometry import mesh
from design.products.mildcountry.assemblies.cam import MildCountry
from design.products.mildcountry.specs import SIZES

# V2.4 can move the bridge (02) to this set after the interchangeability tests.
SHARED = frozenset((3, 5, 7, 9, 11, 12, 13))
SIZED = frozenset((1, 2, 4, 6, 8, 10))


def parts(cam):
    items = cam.build()
    assert len(items) == len({p.name for p in items}) == 13
    for number, part in enumerate(items, 1):
        body = mesh(part.solid)
        body.merge_vertices()
        assert body.is_volume and body.body_count == 1 and body.area_faces.min() > 0, (
            part.name
        )
        materials = cam.materials(number)
        if number == 3:
            (_, base, body), (word, ink, letters) = materials
            assert (base, ink, word) == ("White", "Black", "MILDCOUNTRY")
            assert mesh(letters).body_count == len(word)
            assert (body ^ letters).volume() < 1e-6
            assert abs((body + letters).volume() - part.solid.volume()) < 1e-5
        else:
            (volume,) = materials
            assert volume[2] is part.solid and cam.colors[volume[1]] == part.color
        if part.name.endswith("lobe"):
            assert part.color == cam.colors[cam.spec.accent]
    assert np.isclose(cam.spec.lower_stop - cam.spec.upper_stop, cam.spec.travel + 14.6)
    assert np.all(np.diff([cam.spec.pull(t) for t in np.linspace(0, 1, 125)]) > 0)


def check():
    """Compare actual mesh data. A shared placement can have different poses."""
    cams = [MildCountry(spec) for spec in SIZES.values()]
    for n in SHARED | SIZED:
        bodies = [cam.build()[n - 1].solid for cam in cams]
        volumes = {round(body.volume(), 5) for body in bodies}
        if n in SHARED:
            first = bodies[0].to_mesh()
            for body in bodies[1:]:
                other = body.to_mesh()
                assert np.array_equal(first.vert_properties, other.vert_properties), n
                assert np.array_equal(first.tri_verts, other.tri_verts), n
        else:
            assert len(volumes) == len(cams), n

    # Vary one size input. No other component should need to know its radius.
    red = cams[0]
    variant = MildCountry(replace(red.spec, radius=red.spec.radius + 0.1))
    changed = {
        n
        for n, (a, b) in enumerate(zip(red.build(), variant.build(), strict=True), 1)
        if not np.isclose(a.solid.volume(), b.solid.volume(), atol=1e-7, rtol=0)
    }
    assert changed == {4, 6, 8, 10}, changed
    print(
        "Seven shared print IDs match. Changing Red's radius affects only its lobes.",
        flush=True,
    )
