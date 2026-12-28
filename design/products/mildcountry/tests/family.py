"""Family-level contracts. Part IDs correspond to the print files, starting at 1."""

from dataclasses import replace

import numpy as np

from design.core.geometry import mesh
from design.products.mildcountry import printing, profiles
from design.products.mildcountry.assemblies.cam import MildCountry
from design.products.mildcountry.specs import (
    LOWER_REACH,
    REFERENCE_SIZES,
    SIZES,
    UPPER_REACH,
)

# One physical set of these nine pieces must fit all three stem/lobe kits.
SHARED = frozenset((2, 3, 5, 7, 9, 11, 12, 13, 14))
SIZED = frozenset((1, 4, 6, 8, 10))


def parts(cam):
    items = cam.build()
    assert len(items) == len({p.name for p in items}) == 14
    for number, part in enumerate(items, 1):
        body = mesh(part.solid)
        body.merge_vertices()
        assert body.is_volume and body.body_count == 1 and body.area_faces.min() > 0, (
            part.name
        )
        materials = cam.materials(number)
        if number == 3:
            (_, base, body), (word, ink, letters) = materials
            assert (base, ink, word) == ("Black", "White", "MILDCOUNTRY")
            assert mesh(letters).body_count == len(word)
            assert (body ^ letters).volume() < 1e-6
            assert abs((body + letters).volume() - part.solid.volume()) < 1e-5
        else:
            (volume,) = materials
            assert volume[2] is part.solid and cam.colors[volume[1]] == part.color
        if part.name.endswith("lobe"):
            assert part.color == cam.colors[cam.spec.accent]
    assert np.isclose(
        cam.spec.lower_stop - cam.spec.upper_stop,
        cam.spec.travel + UPPER_REACH + LOWER_REACH,
    )
    assert np.all(np.diff([cam.spec.pull(t) for t in np.linspace(0, 1, 125)]) > 0)


def check():
    """Compare actual mesh data. A shared placement can have different poses."""
    cams = [MildCountry(spec) for spec in SIZES.values()]
    assert SHARED == printing.SHARED_PARTS and SIZED == printing.SIZED_PARTS
    assert set(printing.common_projects("plates")) == {
        "shared",
        "shared_stls",
        "fit",
        "finish",
        "trigger_only",
        "cover_only",
    }
    assert printing.FIT_PARTS.isdisjoint(printing.FINISH_PARTS)
    assert printing.FIT_PARTS | printing.FINISH_PARTS == SHARED
    assert len(SHARED) == 9 and len(SIZED) == 5
    assert SHARED | SIZED == set(range(1, 15))
    for cam in cams:
        assert cam.joint == cams[0].joint
        assert cam.spec.upper_stop == cam.joint.stop
        assert cam.joint.nut_seat - cam.spec.lower_stop >= 0.6
        ref = REFERENCE_SIZES[cam.spec.size]
        assert np.isclose(cam.spec.travel, ref.travel, atol=1e-8, rtol=0)
        assert (cam.spec.radius, cam.spec.sweep, cam.spec.grooves) == (
            ref.radius,
            ref.sweep,
            ref.grooves,
        )
        assert abs(cam.spec.eye - ref.eye) < 0.05
        # Verify the actual lobe envelope, not just its input radius. All
        # through holes and wire details must stay inside the original tread.
        points = profiles.lobe(ref).to_mesh().vert_properties[:, :2]
        mesh_points = cam.build()[3].solid.to_mesh().vert_properties[:, :2]
        for t in np.linspace(0.0, 1.0, 125):
            angle = np.deg2rad(t * ref.sweep)
            direction = [np.cos(angle), np.sin(angle)]
            reference = np.max(points @ direction)
            measured = np.max(mesh_points @ direction)
            assert abs(reference - measured) < 1e-4, (ref.size, t, measured, reference)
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
        "Nine shared print IDs match. Changing Red's radius affects only its lobes.",
        flush=True,
    )
