"""Lay out Alpine toy cam parts by color on 256 mm plates."""

from collections import defaultdict
from struct import Struct


# Binary STL facet: normal, three vertices, attribute bytes.
FACET = Struct("<12fH")


def vertices(face):
    return face[3:6], face[6:9], face[9:12]


def parts(triangles, name, count):
    """Separate touching facets within a named part set, independent of STL order."""
    faces = list(FACET.iter_unpack(triangles))
    attached = defaultdict(list)
    for index, face in enumerate(faces):
        for vertex in vertices(face):
            attached[vertex].append(index)

    pieces = []
    remaining = set(range(len(faces)))
    while remaining:
        queue = [remaining.pop()]
        piece = []
        while queue:
            face = faces[queue.pop()]
            piece.append(face)
            for vertex in vertices(face):
                for other in attached.pop(vertex, ()):
                    if other in remaining:
                        remaining.remove(other)
                        queue.append(other)
        pieces.append(piece)
    if len(pieces) != count:
        raise ValueError(f"{name} has {len(pieces)} parts, expected {count}")
    return sorted(pieces, key=lambda p: min(v for f in p for v in vertices(f)))


class Plate:
    def __init__(self):
        self.bounds = []
        self.triangles = bytearray()

    def add(self, piece, x, y, turn=False):
        """Center a part at bed coordinates (x, y), optionally turned 90 degrees."""
        def rotate(a, b, c):
            return (-b, a, c) if turn else (a, b, c)

        xs, ys, zs = zip(*(rotate(*v) for f in piece for v in vertices(f)))
        dx = round(x - (min(xs) + max(xs)) / 2)
        dy = round(y - (min(ys) + max(ys)) / 2)
        left, right = min(xs) + dx, max(xs) + dx
        front, back = min(ys) + dy, max(ys) + dy
        if min(zs) != 0 or min(left, front, 256 - right, 256 - back) < 13:
            raise ValueError(f"Part at ({x}, {y}) is outside the printable area")
        for x0, x1, y0, y1 in self.bounds:
            if max(left - x1, x0 - right, front - y1, y0 - back) < 7:
                raise ValueError(f"Insufficient spacing for part at ({x}, {y})")
        self.bounds.append((left, right, front, back))

        for face in piece:
            values = list(rotate(*face[:3]))
            for vertex in vertices(face):
                a, b, c = rotate(*vertex)
                values.extend((a + dx, b + dy, c))
            # Larger bed coordinates can round nearby vertices to the same float32.
            packed = FACET.pack(*values, face[-1])
            if len(set(vertices(FACET.unpack(packed)))) != 3:
                raise ValueError(f"Collapsed STL triangle in part at ({x}, {y})")
            self.triangles.extend(packed)


def build_alpine(work, binary_triangles, write_stl, stock_pins, sizes):
    """Use the staged replacement sets so color assignment follows part names."""
    def load(name, count):
        return parts(binary_triangles(work / "replacements" / f"{name}.stl"), name, count)

    outputs = []
    black = Plate()
    housing, = load("Trigger housing", 1)
    for size in sorted(sizes):
        stem, = load(f"Cam #{size} stem", 1)
        links = load(f"Cam #{size} links", 2)
        # Center the same four-piece group on its own or in a column of the set.
        single = Plate()
        for plate, x in [(single, 128), (black, 128 + (size - 2) * 75)]:
            plate.add(stem, x - 23, 128)
            for i, link in enumerate(links):
                plate.add(link, x + 4 + i * 22, 154, turn=True)
            plate.add(housing, x + 15, 80)
        outputs.append(write_stl(work / "alpine" / "single" / f"Cam #{size} black.stl",
                                 f"Alpine #{size} black: stem, two links and housing", single.triangles))

    if set(sizes) != {1, 2, 3}:
        return outputs

    white, orange, red, blue = Plate(), Plate(), Plate(), Plate()
    grips = load("Pin 3", 2)
    hardware = parts(stock_pins, "Stock pins", 4) + load("Pin 5", 4)
    for size, head in enumerate((red, orange, blue), 1):
        x = 128 + (size - 2) * 75
        for i, pin in enumerate(hardware):
            white.add(pin, 44 + i * 24, 128 + (2 - size) * 26)
        for i, grip in enumerate(grips):
            orange.add(grip, x - 12 + i * 24, 173)

        # Leave the back of the #2 plate clear for all three orange spool pairs.
        for i, lobe in enumerate(load(f"Cam #{size} lobes", 4)):
            head.add(lobe, 92 + (i % 2) * 72, (72 if size == 2 else 102) + (i // 2) * 52)

    names = ("01 Black", "02 White", "03 Orange", "04 Red", "05 Blue")
    for name, plate in zip(names, (black, white, orange, red, blue)):
        outputs.append(write_stl(work / "alpine" / f"{name}.stl",
                                 f"Alpine {name}, {len(plate.bounds)} parts", plate.triangles))
    return outputs
