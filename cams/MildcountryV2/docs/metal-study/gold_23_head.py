"""Compatibility names for the V2.3 head comparison against V2.2."""

from gold_23 import GOLD, head

PLATE = head.PLATE
plate = head.plate


def lobe():
    return head.lobe(GOLD)


def ring_path(t, shaft_diameter=head.FIT.groove_diameter):
    return head.ring_path(GOLD, t, shaft_diameter)
