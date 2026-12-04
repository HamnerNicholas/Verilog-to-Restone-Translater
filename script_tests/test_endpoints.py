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

from physical.assembler import assemble_layout
from physical.io_placer import place_io

from routing.endpoints import build_routing_nets
from routing.routing_grid import build_routing_grid

from export.structure_exporter import export_structure


def main():

    netlist = parse_netlist(
        "build/full_adder.json",
        "full_adder"
    )

    errors = validate_netlist(netlist)

    if errors:
        raise ValueError("\n".join(errors))

    library = CellLibrary()
    library.load("cells/definitions/java_26_3")

    mapped = map_netlist(netlist, library)

    placed = place_netlist(
        mapped,
        PlacementSettings(
            channel_width=6,
            cell_spacing=5,
            margin=6
        )
    )

    errors = validate_placement(placed)

    if errors:
        raise ValueError("\n".join(errors))

    layout = assemble_layout(placed)

    external_endpoints = place_io(
        placed,
        layout
    )

    routing_nets = build_routing_nets(
        placed,
        external_endpoints
    )

    grid = build_routing_grid(
        placed,
        layout,
        routing_nets
    )

    print("ROUTING PREPARATION")

    print(f"Dimensions: {layout.dimensions}")
    print(f"Physical blocks: {len(layout.blocks)}")
    print(f"External endpoints: {len(external_endpoints)}")
    print(f"Routing nets: {len(routing_nets)}")

    print("\nROUTING ENDPOINTS")

    for net in routing_nets.values():

        print(f"\nNet {net.net_id}: {net.names}")

        print(f"  Source: {net.source.access}")

        for sink in net.sinks:
            print(f"  Sink:   {sink.access}")

    print("\nROUTING GRID")

    print(f"Occupied: {len(grid.occupied)}")
    print(f"Reserved: {len(grid.reserved)}")
    print(f"Keepout:  {len(grid.keepout)}")
    print(f"Access:   {len(grid.pin_access)}")

    export_structure(
        layout=layout,
        filename="build/full_adder_io.nbt",
        reference_structure=(
            "cells/structures/java_26_3/not_01.nbt"
        )
    )


if __name__ == "__main__":
    main()