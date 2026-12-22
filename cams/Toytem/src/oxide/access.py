"""Check the assembly sequence before installing the bands, in millimetres."""

import manifold3d as md

from . import model


def _parts(front, rear):
    return {n: s for n, _, s in model.assembly(front, rear)}


def _clear(name, solid, fixed, offset=0):
    a = solid.bounding_box()
    for other, obstacle in fixed.items():
        b = obstacle.bounding_box()
        if any(min(a[i + 3], b[i + 3]) - max(a[i], b[i]) < 1e-6 for i in range(3)):
            continue
        volume = (solid ^ obstacle).volume()
        assert volume < 1e-4, (name, other, "approach Z", offset, "overlap", volume)


def _insert(parts, installed, side, *names):
    """Slide the named parts together as a rigid unit from outside the frame."""
    fixed = {n: parts[n] for n in installed}
    for step in range(120, -1, -1):
        z = side * step / 2
        for name in names:
            _clear(name, parts[name].translate((0, 0, z)), fixed, z)
    installed.update(names)


def _screw(parts, installed, side, name, nut, length):
    """Check full-diameter shank, button and straight driver approach to the seat."""
    x0, y0, z0, x1, y1, z1 = parts[name].bounding_box()
    x, y = (x0 + x1) / 2, (y0 + y1) / 2
    tip = z0 if side > 0 else z1
    seat = tip + side * length
    fixed = {k: parts[k] for k in installed}
    n = fixed[nut].bounding_box()
    assert abs(n[0] + n[3] - 2 * x) < 1e-5 and abs(n[1] + n[4] - 2 * y) < 1e-5, name
    # The screw must reach through the full nut, including on the rear face.
    assert side * (n[2 if side > 0 else 5] - tip) >= -1e-5, (name, nut, tip)
    # A continuous cylindrical sweep includes all rotations of the button.
    # The axle has a socket cap, the other eight buttons have a flange.
    radius = 2.85 if length == 50 else 3.45
    shaft = md.Manifold.cylinder(length, 1.5, 1.5, 48)
    button = md.Manifold.cylinder(60, radius, radius, 48)
    _clear(name, shaft.translate((x, y, min(tip, seat))), fixed)
    _clear(name, button.translate((x, y, min(seat, seat + side * 60))), fixed)
    installed.add(name)


def verify():
    # The printed joint and trigger installation are checked in validation.
    installed = {
        "One-piece stem",
        "Thumb saddle",
        "Snap clip",
        "Front trigger",
        "Rear trigger",
    }

    for face, sign in (("Front", 1), ("Rear", -1)):
        # Pull the target bar and release the opposite one for nut access.
        parts = _parts(82, 64) if sign > 0 else _parts(64, 82)
        for hand, lobe, bearing in (("left", "inner", sign), ("right", "outer", -sign)):
            p = f"{face} {hand} "
            _insert(parts, installed, -sign, p + "lower nut")

            # Assemble the upper pivot off the frame. Its screw faces the gap
            # between lobes and can become inaccessible once stacked.
            arm = {p + lobe + " lobe"}
            _insert(parts, arm, -bearing, p + "upper nut")
            _insert(parts, arm, bearing, p + "link")
            _screw(parts, arm, bearing, p + "upper screw M3x8", p + "upper nut", 8)
            _insert(parts, installed, sign, *sorted(arm))
            _screw(parts, installed, sign, p + "lower screw M3x10", p + "lower nut", 10)

    parts = _parts(64, 64)
    _insert(parts, installed, 1, "Front axle sleeve")
    _insert(parts, installed, -1, "Rear axle cap")
    _insert(parts, installed, -1, "Rear axle nut")
    _screw(parts, installed, 1, "Front axle screw M3x50", "Rear axle nut", 50)
    print("Passed frame, four arm and axle insertion checks with all nine fasteners")


if __name__ == "__main__":
    verify()
