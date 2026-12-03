from pathlib import Path

import nbtlib

from .cell import Block, Position


def import_structure(
    filename: str | Path
) -> tuple[Position, list[Block]]:

    structure = nbtlib.load(filename)

    # Extract structure dimensions.
    dimensions = tuple(
        int(value)
        for value in structure["size"]
    )

    palette = structure["palette"]

    blocks = []

    # Resolve each block's palette entry.
    for entry in structure["blocks"]:

        position = tuple(
            int(value)
            for value in entry["pos"]
        )

        state_index = int(entry["state"])

        state = palette[state_index]

        block_type = str(state["id"])

        # Air is implicitly represented by
        # unoccupied positions.
        if block_type == "minecraft:air":
            continue

        properties = {
            str(key): str(value)
            for key, value in state.get(
                "properties", {}
            ).items()
        }

        blocks.append(
            Block(
                position=position,
                block_type=block_type,
                properties=properties
            )
        )

    return dimensions, blocks