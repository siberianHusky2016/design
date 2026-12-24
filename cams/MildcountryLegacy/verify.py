"""Check the MildCountry Legacy print sets without writing any files."""

if __package__:
    from .alpine import build_alpine, parts
    from .export import DESIGNS, PRINTS, SIZES, binary_triangles
else:
    from alpine import build_alpine, parts
    from export import DESIGNS, PRINTS, SIZES, binary_triangles


def check_parts(relative_path, count):
    triangles = binary_triangles(PRINTS / relative_path)
    parts(triangles, relative_path, count)
    return triangles


def check_contents(path, expected):
    if binary_triangles(path) != expected:
        raise ValueError(f"{path.relative_to(PRINTS)} does not match its component STLs")


def main():
    common = check_parts("split/Common.stl", 11)
    stock_pins = binary_triangles(DESIGNS / "source/stock-pins.stl")
    if not common.startswith(stock_pins):
        raise ValueError("Common.stl does not start with the original stock pins")
    check_parts("samples/Marking sample.stl", 1)
    for size in SIZES:
        name = f"Cam #{size}"
        unique = b"".join(
            check_parts(f"replacements/{name} {part}.stl", count)
            for part, count in (("lobes", 4), ("links", 2), ("stem", 1))
        )
        check_contents(PRINTS / "split" / f"{name} unique.stl", unique)
        check_contents(PRINTS / "complete" / f"{name}.stl", common + unique)

    # Recreate the eight plate layouts in memory. This checks part counts,
    # bed margins and spacing without replacing the supplied STLs.
    def check_plate(path, description, triangles):
        check_contents(path, triangles)

    build_alpine(PRINTS, binary_triangles, check_plate, stock_pins, SIZES)
    print("All three kits, eight Alpine plates and the marking sample match.")


if __name__ == "__main__":
    main()
