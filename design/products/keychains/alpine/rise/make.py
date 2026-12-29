"""Export the full Alpine Rise plate and the two replacements for O-ring B."""

from zipfile import ZipFile

from ..oring_b import make as previous
from ..pull import plate
from . import mechanism as m

REPLACE = {"04", "05"}
KIT = m.HERE / "Alpine-rise-A1.3mf"
UPGRADE = m.HERE / "Alpine-rise-parts-04-05.3mf"


def build():
    parts = m.printable()
    kit = plate.export(parts, KIT, name_on_plate="Alpine Rise")
    replacements = {name: p for name, p in parts.items() if name[:2] in REPLACE}
    plate.export(replacements, UPGRADE, name_on_plate="Alpine Rise - replace 04 and 05")
    with (
        ZipFile(previous.KIT.with_suffix(".zip")) as before,
        ZipFile(KIT.with_suffix(".zip")) as after,
        ZipFile(UPGRADE.with_suffix(".zip")) as upgrade,
    ):
        old = {k[:2]: before.read(k) for k in before.namelist()}
        new = {k[:2]: after.read(k) for k in after.namelist()}
        assert len(new) == 7 and old.keys() == new.keys()
        assert {k for k in new if old[k] != new[k]} == REPLACE
        assert {k[:2]: upgrade.read(k) for k in upgrade.namelist()} == {
            k: new[k] for k in REPLACE
        }
    return kit


if __name__ == "__main__":
    for name, obj in build():
        print(name, obj.bounds.mean(axis=0).round(3))
