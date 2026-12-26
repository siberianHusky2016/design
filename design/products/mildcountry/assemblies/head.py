"""Place both lobe stacks, in print-ID order, and the two snap axles."""

from design.core.geometry import Item, pose
from design.products.mildcountry import profiles
from design.products.mildcountry.parts import head


def head_parts(spec, colors, gaps):
    inner, washer, outer = head.stack(gaps)
    lobe = head.lobe(spec)
    accent = colors[spec.accent]
    white = colors["White"]
    half = head.HALF
    for side, label in profiles.SIDES:
        yield Item(
            f"{label} inner lobe",
            lobe,
            pose(half, 0, side * inner, side=-side, mirror=-1),
            accent,
            "inner",
        )
        yield Item(
            f"{label} spacer",
            head.spacer(),
            pose(z=side * washer, side=side),
            white,
            "fixed",
        )
        yield Item(
            f"{label} outer lobe",
            lobe,
            pose(-half, 0, side * outer, side=side),
            accent,
            "outer",
        )
        yield Item(
            f"{label} cap",
            head.plate(),
            pose(z=side * (head.FACE + head.PLATE + head.cap_lift(gaps)), side=-side),
            white,
            "fixed",
        )
    for h, axis in ((-1, "A"), (1, "B")):
        yield Item(f"Axle {axis}", head.axle(h), pose(x=h * half), white, "fixed")
