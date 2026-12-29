"""Build both the complete Alpine O-ring B kit and the three-part upgrade."""

from zipfile import ZipFile

from ..oring import mechanism as original
from ..pull import plate
from . import mechanism as m

REPLACE = {"01", "04", "05"}
KIT = m.HERE / "Alpine-oring-B-A1.3mf"
UPGRADE = m.HERE / "Alpine-oring-B-parts-01-04-05.3mf"


def build():
    parts = m.printable()
    kit = plate.export(parts, KIT, name_on_plate="Alpine O-ring B - 9.2 mm groove")
    replacements = {name: p for name, p in parts.items() if name[:2] in REPLACE}
    plate.export(
        replacements, UPGRADE, name_on_plate="O-ring B - swap 01 04 05 together"
    )
    with (
        ZipFile(original.HERE / "Alpine-oring-A1.zip") as before,
        ZipFile(KIT.with_suffix(".zip")) as after,
        ZipFile(UPGRADE.with_suffix(".zip")) as upgrade,
    ):
        assert set(before.namelist()) == set(after.namelist())
        changed = {
            name for name in after.namelist() if after.read(name) != before.read(name)
        }
        assert {name[:2] for name in changed} == REPLACE
        assert set(upgrade.namelist()) == changed
        assert all(upgrade.read(name) == after.read(name) for name in changed)
    return kit


if __name__ == "__main__":
    for name, obj in build():
        print(name, obj.bounds.mean(axis=0).round(3))
