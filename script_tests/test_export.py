from synthesis.netlist_parser import (
    parse_netlist,
    validate_netlist
)

from cells.library import CellLibrary

from mapping.technology_mapper import map_netlist

from cells.structure_importer import import_structure

from placement.placer import (
    PlacementSettings,
    place_netlist,
    validate_placement
)

from physical.assembler import assemble_layout

from export.structure_exporter import (
    export_structure
)


def main():

    # Load logical netlist.
    netlist = parse_netlist(
        "build/netlist.json",
        "full_adder"
    )

    errors = validate_netlist(netlist)

    if errors:
        raise ValueError("\n".join(errors))

    # Load standard cell library.
    library = CellLibrary()

    library.load(
        "cells/definitions/java_26_3"
    )

    # Technology mapping.
    mapped = map_netlist(
        netlist,
        library
    )

    # Physical placement.
    placed = place_netlist(
        mapped,
        PlacementSettings(
            channel_width=4,
            cell_spacing=3,
            margin=4
        )
    )

    errors = validate_placement(placed)

    if errors:
        raise ValueError("\n".join(errors))

    # Assemble physical blocks.
    layout = assemble_layout(placed)

    print("PHYSICAL ASSEMBLY")
    print(f"Dimensions: {layout.dimensions}")
    print(f"Blocks: {len(layout.blocks)}")

    # Export Minecraft structure.
    print("\nSTRUCTURE EXPORT")

    export_structure(
        layout=layout,
        filename="build/full_adder_placed.nbt",
        reference_structure=(
            "cells/structures/java_26_3/not_01.nbt"
        )
    )

    dimensions, blocks = import_structure(
        "build/full_adder_placed.nbt"
    )

    assert dimensions == layout.dimensions

    imported_blocks = {
        block.position: block
        for block in blocks
    }

    assert imported_blocks == layout.blocks

    print("\nNBT ROUND-TRIP VALIDATION")
    print("Dimensions match.")
    print("Block positions match.")
    print("Block states match.")
    print("Round-trip validation passed.")


if __name__ == "__main__":
    main()