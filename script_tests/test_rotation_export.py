import argparse

from dataclasses import replace

from cells.cell import Block
from cells.library import CellLibrary

from cells.rotation import (
    VALID_ROTATIONS,
    rotate_cell
)

from physical.layout import PhysicalLayout
from physical.io_labels import create_label

from export.structure_exporter import export_structure


OFFSETS = {
    "east":  (1, 0, 0),
    "west":  (-1, 0, 0),
    "north": (0, 0, -1),
    "south": (0, 0, 1)
}

SLOT_SIZE = 18


def translate(position, origin):

    return tuple(
        position[i] + origin[i]
        for i in range(3)
    )


def offset_position(position, facing, distance=1):

    dx, dy, dz = OFFSETS[facing]

    x, y, z = position

    return (
        x + dx * distance,
        y + dy * distance,
        z + dz * distance
    )


def place_foundation(layout, position):

    x, y, z = position

    foundation = (x, y - 1, z)

    if not layout.is_occupied(foundation):

        layout.add_block(
            Block(
                position=foundation,
                block_type="minecraft:stone"
            )
        )


def place_input(layout, position, facing):

    support = offset_position(
        position,
        facing
    )

    lever = offset_position(
        position,
        facing,
        distance=2
    )

    place_foundation(layout, support)

    layout.add_block(
        Block(
            position=support,
            block_type="minecraft:stone"
        )
    )

    layout.add_block(
        Block(
            position=lever,
            block_type="minecraft:lever",
            properties={
                "face": "wall",
                "facing": facing,
                "powered": "false"
            }
        )
    )


def place_output(layout, position, facing):

    lamp = offset_position(
        position,
        facing
    )

    place_foundation(layout, lamp)

    layout.add_block(
        Block(
            position=lamp,
            block_type="minecraft:redstone_lamp",
            properties={
                "lit": "false"
            }
        )
    )


def place_test_cell(
    layout,
    cell,
    origin
):

    # Assemble rotated standard cell.
    for block in cell.blocks:

        layout.add_block(
            replace(
                block,
                position=translate(
                    block.position,
                    origin
                )
            )
        )

    # Attach controls directly to pins.
    for name, pin in cell.pins.items():

        position = translate(
            pin.position,
            origin
        )

        if pin.direction == "input":

            place_input(
                layout,
                position,
                pin.facing
            )

        elif pin.direction == "output":

            place_output(
                layout,
                position,
                pin.facing
            )

        else:

            raise ValueError(
                f"Unsupported pin direction: "
                f"{pin.direction}"
            )


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "library",
        help="Standard cell library directory."
    )

    parser.add_argument(
        "reference",
        help="Reference NBT structure."
    )

    args = parser.parse_args()

    library = CellLibrary()

    library.load(args.library)

    cells = list(library.cells.values())

    layout = PhysicalLayout(
        dimensions=(
            SLOT_SIZE * 4,
            5,
            SLOT_SIZE * len(cells)
        )
    )

    for row, cell in enumerate(cells):

        for column, rotation in enumerate(
            VALID_ROTATIONS
        ):

            rotated = rotate_cell(
                cell,
                rotation
            )

            dx, dy, dz = rotated.dimensions

            slot_x = column * SLOT_SIZE
            slot_z = row * SLOT_SIZE

            # Center cell within its test slot.
            origin = (
                slot_x + (SLOT_SIZE - dx) // 2,
                0,
                slot_z + (SLOT_SIZE - dz) // 2
            )

            place_test_cell(
                layout,
                rotated,
                origin
            )

            # Label each cell orientation.
            create_label(
                layout,
                label=f"{rotation} degrees",
                direction=cell.name,
                x=slot_x + SLOT_SIZE // 2,
                z=slot_z + SLOT_SIZE - 1,
                rotation=0
            )

            print(
                f"{cell.name}: "
                f"rotation={rotation}, "
                f"origin={origin}, "
                f"dimensions={rotated.dimensions}"
            )

    print("\nROTATION EXPORT SUMMARY")

    print(f"Cells: {len(cells)}")

    print(
        f"Instances: "
        f"{len(cells) * len(VALID_ROTATIONS)}"
    )

    print(f"Dimensions: {layout.dimensions}")
    print(f"Blocks: {len(layout.blocks)}")

    export_structure(
        layout=layout,
        filename="build/test_cell_rotations.nbt",
        reference_structure=args.reference
    )


if __name__ == "__main__":
    main()