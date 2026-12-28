"""Export the seven PETG prints. The O-ring comes from the hardware kit."""

from ..pull import plate
from . import mechanism as m


def build():
    return plate.export(
        m.printable(), m.HERE / "Alpine-oring-A1.3mf", name_on_plate="Alpine O-ring"
    )


if __name__ == "__main__":
    for name, obj in build():
        print(name, obj.bounds.mean(axis=0).round(3))
