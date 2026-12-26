"""Kinematic check of the Gold #2 axle snaps and their actual end plates.

A deflected cantilever approximation moves each hook inward 0.35 mm at its
shoulder. This checks passage and retention only. Printed force, springback,
fatigue and the effects of support removal require a bench test.
"""

import manifold3d as md
import numpy as np

import gold_2_head as head
import mechanism as a

SQUEEZE = 0.35
LIP = head.FACE + head.PLATE - 2.4 + 0.1


def squeeze(tip, root, amount):
    def bend(points):
        moved = np.array(points)
        t = np.maximum(0, (moved[:, 2] - root) / (LIP - root))
        # Deflection up to the shoulder, then extend its tangent to the nose.
        shape = np.where(t < 1, t * t * (3 - t) / 2, 1 + 1.5 * (t - 1))
        moved[:, 0] -= np.sign(moved[:, 0]) * amount * shape
        return moved

    return tip.warp_batch(bend)


def check_end(h, side, *, head=head):
    # Reflect either axle end into positive Z, with origin on its own axis.
    stop = head.FACE + (head.SEAT if h == -1 else 0)
    root = stop + 0.75
    rod = head.axle(h).transform(a.pose(side=side)[:3])
    tip = rod.trim_by_plane((0, 0, 1), stop - 0.03).refine_to_length(0.24)
    plate = head.plate().transform(
        a.pose(-h * head.HALF, 0, head.FACE + head.PLATE, side=-1)[:3]
    )
    pressed = squeeze(tip, root, SQUEEZE)
    assert pressed.status() == md.Error.NoError
    points = pressed.to_mesh().vert_properties[:, :3]
    nose = points[points[:, 2] >= LIP - 1e-4]
    radius = np.max(np.linalg.norm(nose[:, :2], axis=1))
    assert radius < 2.16
    assert 2 * np.min(abs(nose[:, 0])) > 0.50
    assert np.isclose(head.FACE + head.PLATE - tip.bounding_box()[5], 0.30)

    for delta in np.linspace(9, 0, 55):
        assert (plate.translate((0, 0, delta)) ^ pressed).volume() < 1e-5, delta
    for travel in np.linspace(SQUEEZE, 0, 12):
        assert (plate ^ squeeze(tip, root, travel)).volume() < 1e-5, travel
    for lift in (0, 0.09, 0.11, 0.15):
        contact = plate.translate((0, 0, lift)) ^ tip
        if lift < 0.10:
            assert contact.volume() < 1e-6
        else:
            # Each independently cut half of the relaxed tip must catch.
            for sign in (-1, 1):
                assert contact.trim_by_plane((sign, 0, 0), 0).volume() > 1e-6
    return 2.25 - radius


def check(*, head=head):
    for h, name in [(-1, "A"), (1, "B")]:
        gaps = [check_end(h, side, head=head) for side in (-1, 1)]
        print(
            f"Axle {name} both ends, minimum squeezed radial clearance {min(gaps):.3f} mm"
        )
    print(
        "Each tip cleared 55 positions and 12 release steps. Both hooks caught at 0.11 mm."
    )


if __name__ == "__main__":
    check()
