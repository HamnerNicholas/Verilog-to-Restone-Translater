from synthesis.netlist_parser import (
    parse_netlist,
    validate_netlist
)

from cells.library import CellLibrary

from mapping.technology_mapper import map_netlist


def main():

    # Load the synthesized netlist.
    netlist = parse_netlist(
        "build/netlist.json",
        "full_adder"
    )

    # Validate logical connectivity.
    errors = validate_netlist(netlist)

    if errors:
        raise ValueError("\n".join(errors))

    # Load our standard cell library.
    library = CellLibrary()

    library.load(
        "cells/definitions/java_26_3"
    )

    # Map logical cells to physical cells.
    mapped = map_netlist(
        netlist,
        library
    )

    print(f"Module: {netlist.name}")
    print(f"Library cells: {len(library.cells)}")
    print(f"Mapped instances: {len(mapped.cells)}")

    total_blocks = 0

    print("\nTECHNOLOGY MAPPING")

    for instance in mapped.cells.values():

        logical = instance.logical_cell
        physical = instance.physical_cell

        print(f"\n{instance.name}")
        print(f"  Primitive: {logical.cell_type}")
        print(f"  Mapped to: {physical.name}")
        print(f"  Dimensions: {physical.dimensions}")
        print(f"  Blocks: {len(physical.blocks)}")
        print(f"  Origin: {instance.origin}")

        print("  Pin mapping:")

        connections = {
            **logical.inputs,
            **logical.outputs
        }

        for name, bits in connections.items():

            pin = physical.pins[name]

            print(
                f"    {name}: Net {bits[0]} "
                f"-> {pin.position}"
            )

        total_blocks += len(physical.blocks)

    print(f"\nTotal cell blocks: {total_blocks}")


if __name__ == "__main__":
    main()