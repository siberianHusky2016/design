"""Export complete and spare-parts plates for Alpine O-ring B."""

from zipfile import ZipFile

from ..pull import plate
from . import mechanism as m

KIT = m.HERE / "Alpine-oring-B-A1.3mf"
SPARES = m.HERE / "Alpine-oring-B-parts-01-04-05.3mf"
SPARE_IDS = {"01", "04", "05"}


def build():
    parts = m.printable()
    kit = plate.export(parts, KIT, name_on_plate="Alpine O-ring B - 9.2 mm groove")
    spares = {name: part for name, part in parts.items() if name[:2] in SPARE_IDS}
    plate.export(spares, SPARES, name_on_plate="Alpine O-ring B - spares 01 04 05")

    # The two layouts must deliver the same bed-oriented parts.
    with (
        ZipFile(KIT.with_suffix(".zip")) as full,
        ZipFile(SPARES.with_suffix(".zip")) as subset,
    ):
        expected = {name for name in full.namelist() if name[:2] in SPARE_IDS}
        assert {name[:2] for name in expected} == SPARE_IDS
        assert set(subset.namelist()) == expected
        assert all(subset.read(name) == full.read(name) for name in expected)
    return kit


if __name__ == "__main__":
    for name, obj in build():
        print(name, obj.bounds.mean(axis=0).round(3))
