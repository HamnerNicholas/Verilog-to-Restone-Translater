from copy import deepcopy
from dataclasses import replace

from .cell import (
    Block,
    CellPin,
    Position,
    StandardCell
)


VALID_ROTATIONS = (0, 90, 180, 270)

HORIZONTAL_DIRECTIONS = (
    "north",
    "east",
    "south",
    "west"
)


def validate_rotation(rotation: int):

    if rotation not in VALID_ROTATIONS:

        raise ValueError(
            f"Unsupported rotation: {rotation}"
        )


def rotate_dimensions(
    dimensions: Position,
    rotation: int
) -> Position:

    validate_rotation(rotation)

    width, height, depth = dimensions

    if rotation in (90, 270):

        return (
            depth,
            height,
            width
        )

    return dimensions


def rotate_position(
    position: Position,
    dimensions: Position,
    rotation: int
) -> Position:

    validate_rotation(rotation)

    x, y, z = position

    width, _, depth = dimensions

    if rotation == 0:

        return (x, y, z)

    if rotation == 90:

        return (
            depth - 1 - z,
            y,
            x
        )

    if rotation == 180:

        return (
            width - 1 - x,
            y,
            depth - 1 - z
        )

    # Rotation = 270 degrees.
    return (
        z,
        y,
        width - 1 - x
    )


def rotate_facing(
    facing: str,
    rotation: int
) -> str:

    validate_rotation(rotation)

    # Vertical directions are unaffected.
    if facing in ("up", "down"):
        return facing

    if facing not in HORIZONTAL_DIRECTIONS:

        raise ValueError(
            f"Unsupported facing: {facing}"
        )

    index = HORIZONTAL_DIRECTIONS.index(
        facing
    )

    steps = rotation // 90

    return HORIZONTAL_DIRECTIONS[
        (index + steps) % 4
    ]


def rotate_properties(
    properties: dict[str, str],
    rotation: int
) -> dict[str, str]:

    validate_rotation(rotation)

    rotated = {}

    for key, value in properties.items():

        # Directional connection properties,
        # such as redstone dust connections.
        if key in HORIZONTAL_DIRECTIONS:

            new_key = rotate_facing(
                key,
                rotation
            )

            rotated[new_key] = value

        # Repeaters, wall torches, observers,
        # pistons and other directional blocks.
        elif key == "facing":

            rotated[key] = rotate_facing(
                value,
                rotation
            )

        # Axis-aligned blocks.
        elif key == "axis":

            if rotation in (90, 270):

                rotated[key] = {
                    "x": "z",
                    "z": "x"
                }.get(value, value)

            else:

                rotated[key] = value

        # Standing signs and other blocks
        # using 16 rotational states.
        elif key == "rotation":

            rotated[key] = str(
                (int(value) + rotation // 90 * 4)
                % 16
            )

        # Preserve all non-directional properties.
        else:

            rotated[key] = value

    return rotated


def rotate_block(
    block: Block,
    dimensions: Position,
    rotation: int
) -> Block:

    return replace(
        deepcopy(block),

        position=rotate_position(
            block.position,
            dimensions,
            rotation
        ),

        properties=rotate_properties(
            block.properties,
            rotation
        )
    )


def rotate_pin(
    pin: CellPin,
    dimensions: Position,
    rotation: int
) -> CellPin:

    return replace(
        pin,

        position=rotate_position(
            pin.position,
            dimensions,
            rotation
        ),

        facing=rotate_facing(
            pin.facing,
            rotation
        )
    )


def rotate_cell(
    cell: StandardCell,
    rotation: int
) -> StandardCell:

    validate_rotation(rotation)

    dimensions = cell.dimensions

    rotated_blocks = [

        rotate_block(
            block,
            dimensions,
            rotation
        )

        for block in cell.blocks
    ]

    rotated_pins = {

        name: rotate_pin(
            pin,
            dimensions,
            rotation
        )

        for name, pin in cell.pins.items()
    }

    rotated_keepout = [

        rotate_position(
            position,
            dimensions,
            rotation
        )

        for position in cell.keepout
    ]

    return replace(
        deepcopy(cell),

        dimensions=rotate_dimensions(
            dimensions,
            rotation
        ),

        blocks=rotated_blocks,

        pins=rotated_pins,

        keepout=rotated_keepout
    )


def generate_rotations(
    cell: StandardCell
) -> dict[int, StandardCell]:

    return {

        rotation: rotate_cell(
            cell,
            rotation
        )

        for rotation in VALID_ROTATIONS
    }