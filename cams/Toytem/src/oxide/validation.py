"""Check assembled hard parts, the two bands and the illustrative ribbon path."""

from itertools import combinations

import manifold3d as md
import numpy as np

from . import access, head, model, snap, stem


def equal_lobe_span(parts):
    """Compare the working webs on a common plane, excluding the tall hubs."""
    sections = []
    for name, _, solid in parts:
        if not name.endswith(" lobe"):
            continue
        lo, hi = solid.bounding_box()[2::3]
        # The backing face is nearest the stem for inner lobes and farthest
        # from it for outer lobes. Slice halfway through the 5.2 mm web.
        positive = name.startswith("Front") == ("inner" in name)
        z = lo + head.THICK / 2 if positive else hi - head.THICK / 2
        web = solid.slice(z)
        sections.append(web.mirror((1, 0)) if "right" in name else web)
    assert len(sections) == 4
    first = sections[0]
    for web in sections[1:]:
        assert (first - web).area() + (web - first).area() < 1e-5
    return -2 * first.bounds()[0]


def check_thumb_joint():
    parts = {name: part for name, _, part in model.assembly()}
    rail, loop, key = (
        parts[n] for n in ("One-piece stem", "Thumb saddle", "Snap clip")
    )
    for solid in (rail, loop, key):
        assert len(solid.decompose()) == 1 and solid.status() == md.Error.NoError

    # Slide both shoes into the open end before closing off the track.
    fixed = {"stem": rail}
    for name in ("Front trigger", "Rear trigger"):
        bar = parts[name]
        for d in np.arange(75, -0.1, -0.5):
            access._clear(name, bar.translate((0, -d, 0)), fixed)
        fixed[name] = bar
        assert (bar.translate((0, 0.2, 0)) ^ rail).volume() > 0.001
        assert (bar.translate((0, -18.2, 0)) ^ loop).volume() > 0.001

    for z in np.arange(30, -0.1, -0.25):
        access._clear("loop", loop.translate((0, 0, z)), fixed, z)
    fixed["loop"] = loop
    assert (loop.translate((0, -0.2, 0)) ^ rail).volume() < 1e-5
    for direction in (
        (0, -0.5, 0),
        (0, 0.5, 0),
        (0, 0, -0.5),
        (-0.5, 0, 0),
        (0.5, 0, 0),
    ):
        assert (loop.translate(direction) ^ rail).volume() > 1, direction

    # X is the remaining installation axis. Check the two tips free at
    # approach, pressed through every wall, and springing apart in the recess.
    # This tests clearances for a prescribed bend, not PETG compliance.
    squeezed = snap.clip(snap.PRESS)
    assert 2 * (snap.GAP - snap.PRESS) > 0.6
    assert snap.HOOK - snap.PRESS < snap.SLOT
    for x in np.arange(38, -0.1, -0.25):
        moving = key if x >= snap.FREE_AT else squeezed
        access._clear("clip", moving.translate((x, 0, 0)), fixed)
    # Each hook must be reachable from the outside without first pulling the
    # clip proud of the loop. Gauge a 0.55 x 1.2 mm straight tweezer tip.
    for fraction in np.linspace(0, 1, 17):
        pressure = fraction * snap.PRESS
        moving = snap.clip(pressure)
        x = snap.FREE_AT + (snap.SQUEEZED_AT - snap.FREE_AT) * fraction
        access._clear("entry", moving.translate((x, 0, 0)), fixed)
        access._clear("release", moving, fixed)
        for sign in (-1, 1):
            y = snap.Y + sign * (snap.HOOK - pressure + 0.275)
            jaw = md.Manifold.cube((15, 0.55, 1.2)).translate(
                (snap.CATCH - 15.2, y - 0.275, snap.Z - 0.6)
            )
            access._clear("tweezer", jaw, {**fixed, "clip": moving})

    # The saddle is entirely subtractive. Even at the extremes of play the
    # installed clip stays inside the original uncut sides of the loop.
    envelope = stem.saddle_base()
    assert (loop - envelope).volume() < 1e-5
    for x in (0, -snap.SEAT - snap.CATCH):
        for y in (-0.25, 0, 0.25):
            assert (key.translate((x, y, 0)) - envelope).volume() < 1e-5
    print("Passed six recessed clip positions and tweezer access checks")

    # Both catches must strike the left stop on withdrawal. The heel must
    # strike the right stop on push-through. Test with rigid, relaxed arms.
    for sign in (-1, 1):
        half = key.trim_by_plane((0, sign, 0), sign * snap.Y)
        assert (half.translate((0.5, 0, 0)) ^ loop).volume() > 0.1
    assert (key.translate((-0.2, 0, 0)) ^ loop).volume() > 0.1
    # Pull towards the logo. Even allowing the key to float between the two
    # slots, a 0.8 mm displacement must meet the wall of at least one slot.
    shifted = loop.translate((0, 0, 0.8))
    assert (shifted ^ rail).volume() < 1e-5
    for z in np.linspace(0, 0.8, 33):
        moved = key.translate((0, 0, z))
        assert max((moved ^ rail).volume(), (moved ^ shifted).volume()) > 0.1
    print(
        "Passed shoe travel, both T sockets, compressed clip path and rigid retention checks"
    )


def verify():
    check_thumb_joint()
    mesh = model.ribbon()[0].copy()
    mesh.merge_vertices(digits_vertex=4)
    assert mesh.is_volume
    cloth = md.Manifold(md.Mesh(np.float32(mesh.vertices), np.uint32(mesh.faces)))
    checks = 0
    spans = []
    for d in np.linspace(64, 82, 33):
        for paired, other in ((True, d), (False, 146 - d)):
            parts = model.assembly(d, other) + [("Ribbon", "ribbon", cloth)]
            if paired:
                spans.append(equal_lobe_span(parts))
            for k, _, part in parts:
                assert part.status() == md.Error.NoError and part.volume() > 0, k
            for (a, _, sa), (b, _, sb) in combinations(parts, 2):
                if any(
                    min(k1, k2) - max(l1, l2) < 1e-6
                    for l1, l2, k1, k2 in zip(
                        sa.bounding_box()[:3],
                        sb.bounding_box()[:3],
                        sa.bounding_box()[3:],
                        sb.bounding_box()[3:],
                    )
                ):
                    continue
                vol = (sa ^ sb).volume()
                assert vol < 1e-4, (d, other, a, b, vol)
            checks += 1
    assert abs(spans[0] - head.spec.front) < 0.05 and np.all(np.diff(spans) < 0)
    print(
        f"Four matching profiles at {len(spans)} positions, {spans[0]:.1f} to {spans[-1]:.1f} mm"
    )
    print(
        "Passed",
        checks,
        "pose checks with",
        len(parts),
        "solids, including paint solids and ribbon",
    )


if __name__ == "__main__":
    verify()
