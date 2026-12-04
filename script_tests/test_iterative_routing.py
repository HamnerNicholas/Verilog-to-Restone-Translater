from copy import deepcopy
import time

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

from routing.global_router import route_all_nets
from routing.validation import validate_routing

from export.structure_exporter import export_structure

from routing.three_d.settings import (
    Routing3DSettings
)

from routing.three_d.volume import (
    expand_routing_volume
)

from routing.three_d.validation import (
    validate_routing_3d
)

from routing.three_d.diagnostics import (
    diagnose_endpoint
)

from routing.three_d.astar import find_path_3d
from routing.three_d.escape_channels import (
    reserve_escape_channels
)

from routing.iterative_router import iterative_route

def calculate_3d_metrics(result):

    positions = set()

    vertical_edges = set()

    for routed in result.routed_nets.values():

        positions.update(routed.wires)

        for path in routed.paths:

            for a, b in zip(path, path[1:]):

                if a[1] != b[1]:

                    vertical_edges.add(
                        tuple(sorted((a, b)))
                    )

    layer_usage = {}

    for x, y, z in positions:

        layer_usage[y] = (
            layer_usage.get(y, 0) + 1
        )

    return {
        "vertical_moves": len(vertical_edges),

        "maximum_elevation": max(
            (p[1] for p in positions),
            default=0
        ),

        "elevated_positions": sum(
            p[1] > 1
            for p in positions
        ),

        "layer_usage": layer_usage
    }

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

    errors = validate_placement(placed)

    if errors:
        raise ValueError("\n".join(errors))

    layout = assemble_layout(placed)

    external_endpoints = place_io(
        placed,
        layout
    )

    settings_3d = Routing3DSettings(
        height=9,
        horizontal_cost=1,
        vertical_cost=3,
        vertical_clearance=3
    )

    # Expand before building the grid.
    expand_routing_volume(
        layout,
        settings_3d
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

    reserved_count = reserve_escape_channels(
        grid,
        routing_nets,
        length=2
    )

    print("\nESCAPE CHANNEL PREPARATION")

    print(
        f"Reserved coordinates: {reserved_count}"
    )

    print(
        f"Protected terminals: "
        f"{len(grid.pin_access)}"
    )

    print("\n3D ENDPOINT VALIDATION")

    for net_id, net in routing_nets.items():

        print("\n" + "=" * 50)
        print(f"Net {net_id}: {net.names}")

        diagnose_endpoint(
            grid,
            net.source,
            net_id,
            settings_3d
        )

        for sink in net.sinks:

            diagnose_endpoint(
                grid,
                sink,
                net_id,
                settings_3d
            )

    print("\nINDEPENDENT 3D PATHFINDING TEST")

    successful = 0
    total = 0

    for net_id, net in routing_nets.items():

        for sink in net.sinks:

            total += 1

            path = find_path_3d(
                grid,
                net.source.access,
                sink.access,
                net_id,
                settings_3d
            )

            if path is None:

                print(
                    f"Net {net_id} -> "
                    f"{sink.owner}.{sink.pin}: FAILED"
                )

            else:

                successful += 1

                print(
                    f"Net {net_id} -> "
                    f"{sink.owner}.{sink.pin}: "
                    f"PASS ({len(path)} positions)"
                )

    print(
        f"\nIndependent connections: "
        f"{successful}/{total}"
    )


    print("3D ROUTING PREPARATION")
    print(f"Dimensions: {layout.dimensions}")
    print(f"Grid dimensions: {grid.dimensions}")
    print(f"Routing nets: {len(routing_nets)}")

    

    initial_order = [
        4, 2, 8, 3, 5, 7, 9, 6
    ]

    best = iterative_route(
        layout,
        grid,
        routing_nets,
        initial_order,
        settings_3d,
        max_attempts=20,
        seed=42
    )

    result = best.result

    print("\nBEST ROUTING SOLUTION")

    print(f"Order: {best.order}")
    print(f"Score: {best.score}")

    print(
        f"Routed nets: "
        f"{len(result.routed_nets)}/{len(routing_nets)}"
    )

    print(f"Failed nets: {len(result.failed_nets)}")
    print(f"Dust: {result.total_dust}")
    print(f"Repeaters: {result.total_repeaters}")
    print(f"Blocks: {len(best.layout.blocks)}")
    print(f"DRC errors: {len(best.errors)}")

    for net_id, reason in result.failed_nets.items():

        print(f"Net {net_id}: {reason}")

    if not best.errors:

        status = (
            "complete"
            if best.success
            else "partial"
        )

        export_structure(
            layout=best.layout,
            filename=(
                f"build/full_adder_iterative_{status}.nbt"
            ),
            reference_structure=(
                "cells/structures/java_26_3/not_01.nbt"
            )
        )
    
    print("\n" + "=" * 50)
    print("STRATEGY COMPARISON")

    metrics = calculate_3d_metrics(result)

    print("\n3D ROUTING METRICS")

    print(
        f"Vertical transitions: "
        f"{metrics['vertical_moves']}"
    )

    print(
        f"Maximum elevation: "
        f"{metrics['maximum_elevation']}"
    )

    print(
        f"Elevated routing positions: "
        f"{metrics['elevated_positions']}"
    )

    print("\nLAYER UTILIZATION")

    for y, count in sorted(
        metrics["layer_usage"].items()
    ):

        print(f"  Y={y}: {count} positions")


if __name__ == "__main__":
    main()