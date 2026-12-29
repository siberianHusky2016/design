"""Check the axial assembly and the illustrated temporary thread loop."""

from shapely import Point
from shapely.ops import unary_union

from design.components.hardware import screw
from design.core.geometry import post, prism

from ..compact.check import disjoint
from ..enclosed.insertion import axial_sweep
from . import band
from . import mechanism as m

HOLD = 1.0
THREAD = (3.8, 10.5)
THREAD_R = 0.2


def seat(center, radius):
    return Point(center).buffer(radius, quad_segs=96)


def thread_shape():
    return unary_union(
        [
            seat((0, 0), band.AXLE_R),
            seat(band.peg(-1, HOLD), band.PEG_R),
            seat(THREAD, THREAD_R),
        ]
    ).convex_hull


def inner_path(front, part):
    # Bound the tapered peg by its full tip diameter over the entire
    # insertion path. Everything else has vertical walls.
    sign = 1 if front else -1
    root = m.INNER_R if front else m.INNER_L + m.FAN
    low = root - m.PEG_H if front else root - 0.1
    envelope = post(2 * m.LIP_R, m.PEG_H + 0.1, low).translate(
        (*band.peg(sign, HOLD), 0)
    )
    path = axial_sweep(part + envelope, 1)
    assert abs((part - path).volume()) < 1e-6
    return path


def check():
    held = m.assembly(HOLD, HOLD)
    stack = {"Sleeve L": held["Sleeve L"]}

    def insert(name, sign=1, path=None):
        part = held[name]
        if path is None:
            path = axial_sweep(part, sign)
        for key, other in stack.items():
            disjoint(path, other, ("insert", name, key))
        stack[name] = part
        return path

    insert("Outer L")
    insert("Frame")
    insert("Inner L", path=inner_path(False, held["Inner L"]))

    # A temporary larger loop clears both the end of the sleeve and the
    # lip of the rear peg by 0.1 mm as the ring is lowered into the groove.
    initial = unary_union(
        [seat((0, 0), m.D / 2 + 0.1), seat(band.peg(-1, HOLD), m.LIP_R + 0.1)]
    ).convex_hull
    r, entry_strain = band.section(initial.length)
    over = prism(initial.buffer(2 * r) - initial, 10, band.Z - r)
    for key, other in stack.items():
        disjoint(over, other, ("slip loop over", key))

    # The thread draws the right-hand strand outward. Use a rectangular
    # envelope with the full cord width and depth for the incoming lobe.
    seats = thread_shape()
    r, setup_strain = band.section(seats.length)
    during = prism(seats.buffer(2 * r) - seats, 2 * r, band.Z - r)
    assert seats.contains(seat(band.peg(1, HOLD), m.LIP_R))
    path = insert("Inner R", path=inner_path(True, held["Inner R"]))
    clearance = path.min_gap(during, 1)
    assert clearance > 0.35
    assert max(entry_strain, setup_strain) < band.pose(m.LIMIT, m.LIMIT).strain
    # The thread can leave along the radial opening above the peg. The
    # rubber is flexible; no force or friction model is assumed here.
    stack["O-ring"] = held["O-ring"]
    for key in ("Outer R", "Sleeve R"):
        insert(key)
    insert("Nut", sign=-1)
    bolt = post(screw.THREAD + 0.025, 20 - m.TIP, m.TIP)
    bolt += post(screw.HEAD_DIAMETER + 0.04, 20 - m.HEAD, m.HEAD)
    assert abs((held["Screw"] - bolt).volume()) < 1e-6
    insert("Screw", path=bolt)
    assert stack.keys() == held.keys()
    print(
        f"Ring over sleeve and peg {entry_strain:.2%}, thread-assisted fit {setup_strain:.2%}, front lip clearance {clearance:.3f} mm"
    )


if __name__ == "__main__":
    check()
