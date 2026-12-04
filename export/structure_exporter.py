from pathlib import Path

import nbtlib

from nbtlib import (
    File,
    Compound,
    List,
    Int,
    String
)

from physical.layout import PhysicalLayout


def export_structure(
    layout: PhysicalLayout,
    filename: str | Path,
    reference_structure: str | Path
) -> Path:

    reference = nbtlib.load(reference_structure)

    data_version = int(
        reference["DataVersion"]
    )

    palette = []
    palette_lookup = {}
    blocks = []

    # Process all physical blocks.
    for position, block in sorted(
        layout.blocks.items()
    ):

        # Identify a unique block state.
        state_key = (
            block.block_type,
            tuple(sorted(
                block.properties.items()
            ))
        )

        # Register new palette entries.
        if state_key not in palette_lookup:

            state_index = len(palette)

            palette_lookup[state_key] = state_index

            state = Compound({
                "id": String(block.block_type)
            })

            if block.properties:

                state["properties"] = Compound({
                    key: String(value)
                    for key, value
                    in block.properties.items()
                })

            palette.append(state)

        else:

            state_index = palette_lookup[state_key]

        # Register block position.
        entry = Compound({

            "pos": List[Int]([
                Int(value)
                for value in position
            ]),

            "state": Int(state_index)
        })

        # Include optional block entity data.
        if block.nbt is not None:

            entry["nbt"] = Compound(
                block.nbt
            )

        blocks.append(entry)

    # Assemble the Minecraft structure.
    structure = File({

        "DataVersion": Int(data_version),

        "size": List[Int]([
            Int(value)
            for value in layout.dimensions
        ]),

        "palette": List[Compound](palette),

        "blocks": List[Compound](blocks),

        "entities": List[Compound]([])

    }, gzipped=True)

    output_path = Path(filename)

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    structure.save(str(output_path))

    print(f"Exported: {output_path}")
    print(f"Dimensions: {layout.dimensions}")
    print(f"Blocks: {len(blocks)}")
    print(f"Palette entries: {len(palette)}")
    print(f"DataVersion: {data_version}")

    return output_path