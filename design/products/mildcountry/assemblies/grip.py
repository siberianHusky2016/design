"""Assemble the slider on its rail and mate the keyed stem to the bridge."""

from design.core.geometry import Item, pose
from design.products.mildcountry.parts import bridge, stem, trigger
from design.products.mildcountry.profiles import TRIGGER, WIDTH, front


def grip_parts(spec, rail, colors):
    return (
        Item("Stem", stem.stem(spec, rail), front(WIDTH / 2), colors["Black"], "fixed"),
        Item("Bridge", bridge.bridge(), pose(z=-WIDTH / 2), colors["Black"], "fixed"),
        Item(
            "Trigger",
            trigger.trigger(rail),
            front(TRIGGER, -spec.rest),
            colors["Black"],
            "slider",
        ),
    )
