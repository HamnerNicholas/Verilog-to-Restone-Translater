import json

from pathlib import Path
from dataclasses import asdict

from .structure_importer import import_structure


def generate_cell(
    structure_file: str | Path,
    metadata_file: str | Path,
    output_file: str | Path
) -> Path:

    # Import physical geometry.
    dimensions, blocks = import_structure(
        structure_file
    )

    # Load engineering metadata.
    with open(metadata_file, "r") as file:
        metadata = json.load(file)

    validate_pins(
        dimensions,
        blocks,
        metadata["pins"]
    )

    # Combine physical and logical information.
    definition = {
        "name": metadata["name"],
        "cell_type": metadata["cell_type"],
        "dimensions": dimensions,
        "pins": metadata["pins"],
        "timing": metadata.get("timing", []),
        "blocks": [
            asdict(block)
            for block in blocks
        ],
        "keepout": metadata.get("keepout", [])
    }

    # Create output directory.
    output_path = Path(output_file)

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    # Export the complete cell definition.
    with open(output_path, "w") as file:
        json.dump(
            definition,
            file,
            indent=4
        )

    print(f"Generated cell: {definition['name']}")
    print(f"Dimensions: {dimensions}")
    print(f"Blocks: {len(blocks)}")
    print(f"Saved to: {output_path}")

    return output_path

def validate_pins(dimensions, blocks, pins):

    block_map = {
        block.position: block
        for block in blocks
    }

    for name, pin in pins.items():

        position = tuple(pin["position"])

        # Verify the pin is within the cell.
        if len(position) != 3 or not all(
            0 <= position[i] < dimensions[i]
            for i in range(3)
        ):
            raise ValueError(
                f"Pin {name} is outside cell bounds."
            )

        # Verify a physical block exists.
        if position not in block_map:
            raise ValueError(
                f"Pin {name} has no physical block."
            )

        block = block_map[position]

        # All initial cell interfaces use repeaters.
        if block.block_type != "minecraft:repeater":
            raise ValueError(
                f"Pin {name} is not a repeater."
            )

        # Verify standardized pin elevation.
        if position[1] != 1:
            raise ValueError(
                f"Pin {name} must be at Y = 1."
            )

        direction = pin["direction"]

        if direction == "input":

            if position[0] != dimensions[0] - 1:
                raise ValueError(
                    f"Input {name} is not on "
                    "the east boundary."
                )

            expected_facing = "east"

        elif direction == "output":

            if position[0] != 0:
                raise ValueError(
                    f"Output {name} is not on "
                    "the west boundary."
                )

            expected_facing = "west"

        else:
            raise ValueError(
                f"Invalid direction for pin {name}."
            )

        if pin["facing"] != expected_facing:
            raise ValueError(
                f"Incorrect facing for pin {name}."
            )

        # Repeaters transmit west when facing east.
        if block.properties.get("facing") != "east":
            raise ValueError(
                f"Repeater at pin {name} "
                "has incorrect orientation."
            )