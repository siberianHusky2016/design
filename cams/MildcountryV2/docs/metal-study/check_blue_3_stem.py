"""Check V2.1 Blue #3 latch motion, both catches and trigger passage in mm."""

import base64
import json

import manifold3d as md
import numpy as np

import blue_3_stem as s
import mechanism as a

# isort: split
import blue_3_bridge as head

FRONT = a.m.front(head.HALF)[:3]


def trigger():
    """Use the complete keyed trigger in the distributed V2.1 assembly."""
    page = (s.HERE / "blue-3-v21.html").read_text()
    data = json.loads(page.split("const {kits, shapes} = ")[1].split(";\n")[0])
    part = next(p for p in data["kits"]["3"]["parts"] if p["name"] == "Trigger")
    v, f, bits, _ = data["shapes"][part["shape"]]
    vertices = np.frombuffer(base64.b64decode(v), "<f4").reshape(-1, 3).copy()
    faces = np.frombuffer(base64.b64decode(f), f"<u{bits // 8}").reshape(-1, 3)
    body = md.Manifold(md.Mesh(vertices, faces.astype("u4")))
    pose = np.frombuffer(base64.b64decode(part["poses"]), "<f4")[:12].reshape(3, 4)
    assert body.status() == md.Error.NoError and body.volume() > 0
    return body.transform(pose)


def clear(first, second, where):
    overlap = (first ^ second).volume()
    assert overlap < 1e-4, (where, overlap)


def check_joint():
    bridge = head.bridge().translate((0, 0, -head.HALF))
    latch = s.latch().transform(FRONT)
    assert s.ARM - s.SPLIT >= 1.79 and s.PAD - 3.8 >= 0.59

    # Validate a centered fit and a shift toward either wall. Confirm that
    # the two separate shoulders both obstruct withdrawal after 0.30 mm.
    for offset in [-0.20, 0, 0.20]:
        shifted = latch.translate((0, 0, offset))
        clear(bridge, shifted.translate((0, -0.299, 0)), ("seated", offset))
        hit = bridge ^ shifted.translate((0, -0.40, 0))
        for side in [-1, 1]:
            half = md.Manifold.cube((20, 80, 10), True).translate((0, -40, 5 * side))
            assert (hit ^ half).volume() > 0.12, ("missing catch", side, offset)

    # The nose enters freely, then the ramp guides each leg inward. Exercise
    # the same path in reverse for withdrawal, with the pads held in.
    pressed = s.pressed_latch(s.PRESS).transform(FRONT)
    gaps = []
    for shift in np.linspace(s.TIP, 0, 125):
        fraction = np.clip((s.TIP - shift) / (s.TIP - s.RAMP), 0, 1)
        entering = (
            pressed
            if fraction == 1
            else s.pressed_latch(fraction * s.PRESS).transform(FRONT)
        )
        socket = bridge.translate((0, shift, 0))
        clear(socket, entering, ("insertion", shift))
        gaps.append(socket.min_gap(pressed, 1))
    assert min(gaps) > 0.19, min(gaps)

    for press in np.linspace(0, s.PRESS, 21):
        part = s.pressed_latch(press)
        clear(bridge, part.transform(FRONT), ("release", press))
        # Ignore the U-shaped root when measuring the space between legs.
        tips = part.trim_by_plane((0, 1, 0), -head.STOP + s.ROOT + 1).decompose()
        assert len(tips) == 2 and tips[0].min_gap(tips[1], 2) > 0.95, press
    print(
        f"125 insertion and withdrawal positions, {min(gaps):.3f} mm minimum pressed clearance"
    )
    print("21 squeeze positions and both retaining shoulders passed")


def check_trigger():
    hub = trigger()
    bridge = head.bridge().translate((0, 0, -head.HALF))
    latch = s.latch().transform(FRONT)
    # The relaxed tips, including the beveled pad corners, must clear the bore.
    gaps = [latch.min_gap(hub.translate((0, y, 0)), 1) for y in np.linspace(0, 50, 81)]
    assert min(gaps) > 0.24, min(gaps)
    print(
        f"81 trigger assembly positions, {min(gaps):.3f} mm minimum relaxed pad clearance"
    )

    for sample in [True, False]:
        stem = s.stem(sample=sample).transform(FRONT)
        clear(stem, bridge, "seating face")
        travel = 21 - 14.6 if sample else s.grip.SPEC.travel
        for y in np.linspace(0, travel, 125):
            position = hub.translate((0, -y, 0))
            clear(position, stem, ("stem", y))
            clear(position, bridge, ("bridge", y))
        assert (hub.translate((0, 0.1, 0)) ^ bridge).volume() > 0.1
        assert (hub.translate((0, -travel - 0.1, 0)) ^ stem).volume() > 0.1
        print(
            f"{'Sample' if sample else 'Stem'}: 125 positions, {travel:.2f} mm travel, both stops passed"
        )


if __name__ == "__main__":
    check_joint()
    check_trigger()
