import argparse

from copy import deepcopy

from cells.library import CellLibrary

from cells.rotation import (
    VALID_ROTATIONS,
    rotate_cell,
    rotate_position,
    rotate_facing,
    generate_rotations
)


OFFSETS = {
    "east":  (1, 0, 0),
    "west":  (-1, 0, 0),
    "north": (0, 0, -1),
    "south": (0, 0, 1),
    "up":    (0, 1, 0),
    "down":  (0, -1, 0)
}


def get_access(pin):

    x, y, z = pin.position

    dx, dy, dz = OFFSETS[pin.facing]

    return (
        x + dx,
        y + dy,
        z + dz
    )


def validate_bounds(cell):

    width, height, depth = cell.dimensions

    occupied = set()

    for block in cell.blocks:

        x, y, z = block.position

        assert (
            0 <= x < width
            and 0 <= y < height
            and 0 <= z < depth
        ), (
            f"Block outside cell: "
            f"{block.position}"
        )

        assert block.position not in occupied, (
            f"Duplicate block: "
            f"{block.position}"
        )

        occupied.add(block.position)

    for name, pin in cell.pins.items():

        assert pin.position in occupied, (
            f"Missing physical pin: {name}"
        )

        x, y, z = get_access(pin)

        assert not (
            0 <= x < width
            and 0 <= y < height
            and 0 <= z < depth
        ), (
            f"Pin access inside footprint: "
            f"{name}"
        )


def validate_pin_rotation(
    original,
    rotated,
    rotation
):

    for name, pin in original.pins.items():

        original_access = get_access(pin)

        expected_access = rotate_position(
            original_access,
            original.dimensions,
            rotation
        )

        actual_access = get_access(
            rotated.pins[name]
        )

        assert actual_access == expected_access, (
            f"Incorrect access rotation: {name}"
        )


def validate_round_trip(cell):

    rotated = deepcopy(cell)

    # Four consecutive 90-degree rotations
    # must reproduce the original cell.
    for _ in range(4):

        rotated = rotate_cell(
            rotated,
            90
        )

    assert rotated == cell, (
        "Four rotations did not restore "
        "the original cell."
    )


def validate_inverse(cell):

    for rotation in VALID_ROTATIONS:

        rotated = rotate_cell(
            cell,
            rotation
        )

        inverse = (-rotation) % 360

        restored = rotate_cell(
            rotated,
            inverse
        )

        assert restored == cell, (
            f"Inverse rotation failed: "
            f"{rotation}"
        )


def test_cell(cell):

    original = deepcopy(cell)

    print("\n" + "=" * 50)
    print(f"CELL: {cell.name}")
    print("=" * 50)

    variants = generate_rotations(cell)

    for rotation, rotated in variants.items():

        validate_bounds(rotated)

        validate_pin_rotation(
            cell,
            rotated,
            rotation
        )

        assert len(rotated.blocks) == len(
            cell.blocks
        )

        assert rotated.timing == cell.timing

        assert (
            rotated.sequential
            == cell.sequential
        )

        print(f"\nRotation: {rotation}")
        print(f"Dimensions: {rotated.dimensions}")
        print(f"Blocks: {len(rotated.blocks)}")

        for name, pin in rotated.pins.items():

            print(
                f"  {name}: "
                f"position={pin.position}, "
                f"facing={pin.facing}, "
                f"access={get_access(pin)}"
            )

        print("Geometry validation: PASS")

    validate_round_trip(cell)

    print("\n360-degree round trip: PASS")

    validate_inverse(cell)

    print("Inverse rotation: PASS")

    assert cell == original

    print("Original cell unchanged: PASS")


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "library",
        help="Standard cell library directory."
    )

    args = parser.parse_args()

    library = CellLibrary()

    library.load(args.library)

    # Verify the direction convention.
    assert rotate_facing("east", 90) == "south"
    assert rotate_facing("south", 90) == "west"
    assert rotate_facing("west", 90) == "north"
    assert rotate_facing("north", 90) == "east"

    for cell in library.cells.values():

        test_cell(cell)

    print("\n" + "=" * 50)
    print("ROTATION TEST COMPLETE")
    print("=" * 50)

    print(f"Cells tested: {len(library.cells)}")

    print(
        f"Orientations tested: "
        f"{len(library.cells) * 4}"
    )

    print("All rotation tests passed.")


if __name__ == "__main__":
    main()