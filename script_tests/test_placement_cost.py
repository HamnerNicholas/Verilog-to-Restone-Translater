from synthesis.netlist_parser import (
    parse_netlist,
    validate_netlist
)

from cells.library import CellLibrary

from mapping.technology_mapper import map_netlist

from placement.placer import (
    PlacementSettings,
    place_netlist
)

from placement.cost import evaluate_placement

from physical.assembler import assemble_layout
from physical.io_placer import place_io

from routing.endpoints import build_routing_nets


def main():

    netlist = parse_netlist(
        "build/full_adder.json",
        "full_adder"
    )

    errors = validate_netlist(netlist)

    if errors:
        raise ValueError("\n".join(errors))

    library = CellLibrary()

    library.load(
        "cells/definitions/java_26_3"
    )

    mapped = map_netlist(netlist, library)

    placed = place_netlist(
        mapped,
        PlacementSettings(
            channel_width=6,
            cell_spacing=5,
            margin=6
        )
    )

    layout = assemble_layout(placed)

    external_endpoints = place_io(
        placed,
        layout
    )

    routing_nets = build_routing_nets(
        placed,
        external_endpoints
    )

    cost = evaluate_placement(
        routing_nets,
        layout.dimensions
    )

    print("PLACEMENT COST ANALYSIS")

    for net_id, net_cost in cost.nets.items():

        print(f"\nNet {net_id}")

        print(
            f"  Manhattan: "
            f"{net_cost.manhattan_length}"
        )

        print(f"  HPWL: {net_cost.hpwl}")
        print(f"  Fanout: {net_cost.fanout}")

    print("\nPLACEMENT SUMMARY")

    print(f"Dimensions: {cost.dimensions}")
    print(f"Area: {cost.area}")
    print(f"Volume: {cost.volume}")

    print(
        f"Total Manhattan: "
        f"{cost.total_manhattan}"
    )

    print(f"Total HPWL: {cost.total_hpwl}")
    print(f"Longest net: {cost.max_net_length}")


if __name__ == "__main__":
    main()