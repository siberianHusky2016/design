"""Single-color A1 trial. Print the two loose spirals flat without brims."""

import json
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from design.components.printing import bambu

from ..pull import plate
from . import mechanism as m


def build():
    path = m.HERE / "Alpine-enclosed-A1.3mf"
    bodies = plate.export(m.printable(), path, name_on_plate="Alpine enclosed")
    # An outer brim otherwise runs between the open spiral turns. Avoid
    # leaving a sliver of loose PETG inside either closed chamber.
    with ZipFile(path) as project:
        files = {key: project.read(key) for key in project.namelist()}
    tree = ET.fromstring(files[bambu.MODEL_SETTINGS])
    springs = [
        obj
        for obj in tree.findall("object")
        if bambu.values(obj)["name"].endswith(" spring")
    ]
    assert len(springs) == 2
    for obj in springs:
        bambu.metadata(obj, brim_type="no_brim", brim_width=0)
    files[bambu.MODEL_SETTINGS] = ET.tostring(
        tree, encoding="utf-8", xml_declaration=True
    )
    bambu.archive(path, files)
    plate._check_project(path, bodies, json.loads(files[bambu.SETTINGS]))
    return bodies


if __name__ == "__main__":
    for name, obj in build():
        print(name, obj.bounds.mean(axis=0).round(3))
