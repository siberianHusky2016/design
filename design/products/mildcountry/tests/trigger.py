"""Check PETG trigger geometry. These sections do not establish printed strength."""

import numpy as np

from design.components.hardware import wire
from design.core.geometry import mesh
from design.products.mildcountry import finger_fit, profiles
from design.products.mildcountry.parts import trigger, wires
from design.products.mildcountry.specs import LOWER_REACH, UPPER_REACH


def check(cam):
    body = cam.build()[2].solid
    tip = trigger.PAD_END + trigger.TIP_RADIUS
    assert np.allclose(
        body.bounding_box(),
        [-tip, -LOWER_REACH, 0, tip, UPPER_REACH, 2 * profiles.TRIGGER],
    )

    # Only the wings beyond the wire saddles may need exterior support.
    blank = mesh(trigger._blank())
    overhang = (blank.triangles_center[:, 2] > 1e-5) & (
        blank.face_normals[:, 2] < -np.sqrt(0.5) - 2e-5
    )
    assert np.all(np.abs(blank.triangles[overhang, :, 0]) >= 19.5 - 1e-5)
    assert body.slice(0.1).area() > 315

    # Check the actual lip and both curves, including the rounded edges.
    # Each section runs from the back to the front and returns along the
    # opposite edge. Reversing each half mirrors the two corner arcs.
    profile = trigger._sections()
    wings = profile[np.abs(profile[:, 0, 0]) >= 22.6]
    edges = wings.reshape(len(wings), 2, -1, 3)
    reflected = edges[:, :, ::-1] * [1, 1, -1] + [0, 0, 2 * profiles.TRIGGER]
    assert np.allclose(edges, reflected)
    # The lettered face stays flat through the wire ports. At the end of
    # the finger pad, both faces have turned in 3.3 mm before the lip roll.
    at_pad = np.isclose(np.abs(wings[:, 0, 0]), 31.2)
    assert at_pad.sum() == 2 and np.allclose(wings[at_pad, :, 2].min(axis=1), 3.3)
    assert np.isclose(np.ptp(wings[-1, :, 2]), 7.6)
    assert np.isclose(trigger.WINDOW_X, 25.4)

    # Slice perpendicular to the wings through both rows of wire holes.
    cross = body.rotate((0, -90, 0))
    ports = np.array([wires.LEVEL - wire.PAIR, wires.LEVEL + wire.PAIR])
    for side in (-1, 1):
        sections = [cross.slice(side * x).area() for x in ports]
        assert sections[0] >= 89.84 and sections[1] >= 83.36
        # Check the web on each side of the two through bores, away from
        # the flared entries. Keep the hole pair and the wire centerline.
        for x in ports:
            hits = body.ray_cast((side * x, -3, -1), (side * x, -3, 20))
            z = np.array([hit.position[2] for hit in hits])
            assert len(z) == 6 and min(z[1] - z[0], z[5] - z[4]) >= 2.79
            assert np.allclose(z[[2, 4]] - z[[1, 3]], wire.PORT)
        # Keep material above and below the relief windows and out to the lip.
        center = side * trigger.WINDOW_X
        window = body.ray_cast((center, -0.4, -1), (center, -0.4, 20))
        z = [hit.position[2] for hit in window]
        assert len(z) == 4 and min(z[1] - z[0], z[3] - z[2]) >= 4.0
        assert np.isclose(z[1] + z[2], 2 * profiles.TRIGGER)
        assert (
            min(cross.slice(x).area() for x in np.linspace(center - 2, center + 2, 41))
            > 55
        )
    # A rigid cylinder lies across the wing. Its round side can overhang
    # the lip, but the actual tangent must land on solid plastic inboard.
    assert finger_fit.shelf() >= 15.9
    for gauge in finger_fit.seats(cam.rail):
        for side in (-1, 1):
            probe = finger_fit.seat(body, side, gauge.diameter)
            assert np.isclose(probe.height, gauge.height)
            assert probe.height > probe.diameter / 2
            assert trigger.WINDOW_X + 1.85 < probe.contact < tip - 3.0
            assert np.isclose(probe.contact, gauge.contact)
    print(
        f"Trigger {2 * tip:.1f} mm. Net sections through the paired bores "
        f"{sections[0]:.2f} and {sections[1]:.2f} mm²."
    )
