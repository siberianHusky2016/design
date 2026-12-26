"""Bind the family grip to Gold for the V2.3 comparison checks."""

from gold_23 import GOLD

# isort: split
from design.products.mildcountry.parts import bridge as neck
from design.products.mildcountry.parts import stem as rail

SIDE, PANEL, DEPTH, FLOOR = rail.SIDE, rail.PANEL, rail.DEPTH, rail.FLOOR


def profiles():
    return rail.profiles(GOLD)


def stem():
    return rail.stem(GOLD)


def bridge():
    return neck.bridge(GOLD)


def paint():
    return rail.paint(GOLD)
