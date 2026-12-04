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

from physical.assembler import assemble_layout
from physical.io_placer import place_io

from routing.endpoints import build_routing_nets
from routing.routing_grid import build_routing_grid
from routing.astar import find_path

from routing.materializer import (
    materialize_route,
    update_wire_connections
)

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

    grid = build_routing_grid(
        placed,
        layout,
        routing_nets
    )

    # Find the carry output net by name.
    net = routing_nets[7]

    source = net.source
    sink = net.sinks[0]

    path = find_path(
        grid,
        source.access,
        sink.access,
        net.net_id
    )

    if path is None:
        raise RuntimeError("No route found.")

    print("SINGLE NET ROUTING")
    print(f"Net: {net.net_id}")
    print(f"Names: {net.names}")
    print(f"Source: {source.access}")
    print(f"Sink: {sink.access}")

    print("\nPATH")

    for position in path:
        print(position)

    repeaters = materialize_route(
        layout,
        grid,
        path,
        net.net_id
    )

    update_wire_connections(
        layout,
        path,
        source.position,
        sink.position
    )

    print("\nROUTING SUMMARY")
    print(f"Path length: {len(path) - 1}")
    print(f"Wire positions: {len(path)}")
    print(f"Repeaters: {repeaters}")
    print(f"Physical blocks: {len(layout.blocks)}")

    export_structure(
        layout=layout,
        filename="build/full_adder_single_route_V2.nbt",
        reference_structure=(
            "cells/structures/java_26_3/not_01.nbt"
        )
    )


if __name__ == "__main__":
    main()