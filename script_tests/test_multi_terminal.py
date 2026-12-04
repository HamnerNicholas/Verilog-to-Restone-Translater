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

from routing.router import route_net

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

    net = routing_nets[8]

    routed = route_net(
        layout,
        grid,
        net
    )

    print("MULTI-TERMINAL ROUTING")

    print(f"Net: {net.net_id}")
    print(f"Names: {net.names}")
    print(f"Source: {net.source.access}")

    print(
        f"Connected sinks: "
        f"{len(routed.connected_sinks)}/{len(net.sinks)}"
    )

    print("\nROUTED PATHS")

    for index, path in enumerate(routed.paths):

        print(f"\nPath {index + 1}:")

        for position in path:

            wire = routed.wires[position]

            component = (
                "Repeater"
                if wire.is_repeater
                else "Dust"
            )

            print(
                f"  {position}: "
                f"{component}, "
                f"strength={wire.signal_strength}"
            )

    print("\nROUTING SUMMARY")

    print(f"Paths: {len(routed.paths)}")
    print(f"Dust blocks: {routed.dust_count}")
    print(f"Repeaters: {routed.repeater_count}")
    print(f"Routing positions: {len(routed.wires)}")
    print(f"Physical blocks: {len(layout.blocks)}")

    assert len(routed.connected_sinks) == len(net.sinks)

    for sink in net.sinks:

        assert sink.access in routed.wires

        assert (
            routed.wires[sink.access].signal_strength > 0
        )

    print("\nMulti-terminal validation passed.")

    export_structure(
        layout=layout,
        filename="build/full_adder_multi_terminal.nbt",
        reference_structure=(
            "cells/structures/java_26_3/not_01.nbt"
        )
    )


if __name__ == "__main__":
    main()