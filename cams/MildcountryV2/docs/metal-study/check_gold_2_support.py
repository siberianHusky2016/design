"""Check the two mirrored supports on each Gold #2 cap and bridge face.

Dimensions in mm. On the outer lobe the pivot sits at (0, 0) and the second
axle at (14.6, 0). Reflect across the midplane between axles for the inner lobe.
The rigid sweep checks backing, ring tracking and nominal running clearance.
A print must establish actual tilt, wear, drag and deflection.
"""

import numpy as np
from shapely import LineString, Point, Polygon, polygons, union_all
from shapely.affinity import rotate, scale, translate

import gold_2_head as head
import gold_2_stem as stem
import mechanism as a

m = a.m
GOLD = head.GOLD
PITCH = 2 * m.HALF
RADIUS = head.FAR_RADIUS
WIDTH = head.PAD_WIDTH
POSITIONS = np.linspace(0.0, 1.0, 225)


def _contact_face(solid):
    """Read the actual stud-side triangles. Exclude windows, slots and saddles."""
    mesh = solid.to_mesh()
    triangles = mesh.vert_properties[mesh.tri_verts, :3]
    flat = np.all(np.isclose(triangles[:, :, 2], m.LAYER), axis=1)
    return union_all(polygons(triangles[flat, :, :2])).buffer(0)


def gold_faces():
    return _contact_face(a.lobe(GOLD)), _contact_face(head.lobe())


def pad(far=True):
    return translate(head.pad_profile(-1, far), xoff=m.HALF)


def ring_paths(diameter):
    # The 1 mm return may ride up from the groove onto the full shaft.
    return [LineString(head.ring_path(t, diameter)) for t in POSITIONS]


def check_stud():
    """Measure both diameters on the finished lobe, including the retaining edge."""
    center = Point(*m.STUD)
    for height, diameter in (
        (0.75, head.STUD_D),
        (2.20, head.STUD_D),
        (3.35, head.LIP_D),
        (head.STUD_HEIGHT - 0.01, head.LIP_D),
    ):
        section = head.lobe().slice(m.LAYER + height).to_polygons()
        (post,) = [p for p in section if Polygon(p).contains(center)]
        assert np.allclose(
            np.linalg.norm(post - m.STUD, axis=1), diameter / 2, atol=0.005
        )
    assert np.isclose((head.LIP_D - head.STUD_D) / 2, head.RING_D)
    # At either end of stack play, the ring center lies 1.0–1.4 mm above
    # the moving lobe. Check that its section stays between root and lip.
    assert 1.0 - head.RING_D / 2 >= 0.5
    assert 1.4 + head.RING_D / 2 < 2.25
    assert np.isclose(4.0 - head.STUD_HEIGHT, 0.20)
    print(f"Stud Ø{head.STUD_D}, lip Ø{head.LIP_D}, radial overhang {head.RING_D:.2f}.")


def check_pair(name, solid, face, direction):
    """Confirm that both stationary pads exist on the exported solid."""
    section = solid.slice(face + direction * 1.0).to_polygons()
    assert len(section) == 2, name
    left, right = sorted((Polygon(p) for p in section), key=lambda p: p.centroid.x)
    assert scale(left, xfact=-1, origin=(0, 0)).hausdorff_distance(right) < 1e-4
    backing = max(
        (Polygon(p) for p in solid.slice(face - direction * 0.01).to_polygons()),
        key=lambda p: p.area,
    )
    for footprint, far in ((left, False), (right, True)):
        expected = head.pad_profile(-1, far)
        assert footprint.hausdorff_distance(expected) < 0.01, name
        assert (
            backing.contains(footprint) and backing.boundary.distance(footprint) > 0.20
        ), name
    tip = solid.bounding_box()[5 if direction == 1 else 2]
    assert np.isclose((tip - face) * direction, head.PAD_HEIGHT), name


def check():
    check_stud()
    check_pair("End cap", head.plate(), head.PLATE, 1)
    check_pair("Left bridge face", stem.bridge(), 0, -1)
    check_pair("Right bridge face", stem.bridge(), 2 * a.SIDE, 1)
    print("Two identical caps and both bridge faces carry eight mirrored pads.")
    old, new = gold_faces()
    contacts = [pad(False), pad(True)]
    # The larger pad cross-section below the rounded tip is conservative.
    for footprint in contacts:
        assert new.contains(footprint)
    assert contacts[0].distance(Point(0, 0)) - 4.5 > 0.19
    assert contacts[1].distance(Point(PITCH, 0)) - 3.95 > 0.74
    lip = Point(*m.STUD).buffer(head.LIP_D / 2, quad_segs=48)
    supported, readings = [], []
    for t in POSITIONS:
        angle = GOLD.sweep * t
        pair = [rotate(p, angle, origin=(0, 0)) for p in contacts]
        if old.contains(pair[1]):
            supported.append(round(angle, 2))
        assert all(new.contains(p) and p.disjoint(lip) for p in pair), t
        readings.append(
            [new.boundary.distance(p) for p in pair]
            + [min(lip.distance(p) for p in pair)]
        )
    assert supported == list(np.arange(21.25, 27, 0.25))
    near, far, stud_gap = np.min(readings, axis=0)
    assert min(near, far) > 0.49
    assert stud_gap > 6
    print(
        f"{len(POSITIONS)} poses through {GOLD.sweep} degrees. Stock far pad backed at {len(supported)}."
    )
    print(
        f"Minimum solid margin at the pivot end {near:.3f}, at the slot end {far:.3f}. "
        f"Pad to moving stud lip {stud_gap:.3f}."
    )
    pair = contacts[0] | contacts[1]
    for diameter, limit in [(5.4, 0.99), (5.8, 0.79)]:
        paths = ring_paths(diameter)
        assert all(path.is_ring for path in paths)
        assert np.all(np.diff([p.length for p in paths]) > 0)
        gap = min(pair.distance(path) for path in paths) - head.RING_D / 2
        assert gap > limit
        print(f"1 mm return on Ø{diameter} surface, minimum pad gap {gap:.3f}.")
    # With the boss bottomed in its pocket, all 0.4 mm of stack play can
    # move elsewhere. The lobe must still turn without preload from the pads.
    boss = head.lobe().bounding_box()[5] - m.LAYER
    gap = boss - head.SEAT - head.PAD_HEIGHT
    assert np.isclose(gap, 0.2)
    print(f"Minimum axial clearance for parallel faces {gap:.2f}.")


if __name__ == "__main__":
    check()
