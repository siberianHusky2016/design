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

    # Inspect the exterior before drilling. The guide, wire holes and short
    # pad windows have their own bridge spans in the slice.
    blank = mesh(trigger._blank())
    above_bed = blank.triangles_center[:, 2] > 1e-5
    assert blank.face_normals[above_bed, 2].min() >= -np.sqrt(0.5) - 2e-5
    assert body.slice(0.1).area() > 350

    # Slice perpendicular to the wings through both rows of wire holes.
    # V2.3 net material areas through these rows were 89.84 and 83.36 mm².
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
