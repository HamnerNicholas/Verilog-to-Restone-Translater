from synthesis.netlist_parser import (
    parse_netlist,
    validate_netlist
)

from cells.library import CellLibrary

from mapping.technology_mapper import map_netlist

from placement.placer import (
    PlacementSettings,
    place_netlist,
    validate_placement
)


def main():

    netlist = parse_netlist(
        "build/netlist.json",
        "full_adder"
    )

    errors = validate_netlist(netlist)

    if errors:
        raise ValueError("\n".join(errors))

    library = CellLibrary()

    library.load(
        "cells/definitions/java_26_3"
    )

    mapped = map_netlist(
        netlist,
        library
    )

    settings = PlacementSettings(
        channel_width=4,
        cell_spacing=3,
        margin=4
    )

    placed = place_netlist(
        mapped,
        settings
    )

    print(f"Module: {netlist.name}")
    print(f"Cells: {len(mapped.cells)}")
    print(f"Dimensions: {placed.dimensions}")

    print("\nPLACEMENT RESULTS")

    for name, instance in mapped.cells.items():

        print(f"\n{name}")

        print(
            f"  Cell: "
            f"{instance.physical_cell.name}"
        )

        print(f"  Stage: {placed.stages[name]}")
        print(f"  Origin: {instance.origin}")

        print("  Pins:")

        for pin_name in instance.physical_cell.pins:

            position = placed.get_pin_position(
                name,
                pin_name
            )

            access = placed.get_pin_access_position(
                name,
                pin_name
            )

            print(
                f"    {pin_name}: {position}"
                f" -> Access: {access}"
            )

    print("\nPLACEMENT VALIDATION")

    errors = validate_placement(placed)

    if errors:

        for error in errors:
            print(f"ERROR: {error}")

        raise SystemExit(1)

    else:

        print("Placement validation passed.")


if __name__ == "__main__":
    main()