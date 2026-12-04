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
            channel_width=12,
            cell_spacing=10,
            margin=12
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

    strategies = [
        "longest_first",
        "shortest_first",
        "fanout_first"
    ]

    summaries = []

    for strategy in strategies:

        print("\n" + "=" * 50)

        # Start every strategy from the same
        # unrouted physical layout.
        trial_layout = deepcopy(layout)
        trial_grid = deepcopy(grid)

        start = time.perf_counter()

        result = route_all_nets(
            trial_layout,
            trial_grid,
            routing_nets,
            strategy=strategy
        )

        elapsed = time.perf_counter() - start

        errors = validate_routing(
            trial_layout,
            trial_grid,
            result
        )

        print("\nROUTING SUMMARY")

        print(f"Strategy: {strategy}")

        print(
            f"Routed nets: "
            f"{len(result.routed_nets)}"
            f"/{len(routing_nets)}"
        )

        print(f"Failed nets: {len(result.failed_nets)}")
        print(f"Dust blocks: {result.total_dust}")
        print(f"Repeaters: {result.total_repeaters}")
        print(f"Physical blocks: {len(trial_layout.blocks)}")
        print(f"Routing time: {elapsed:.3f} seconds")

        if errors:

            print("\nDRC ERRORS")

            for error in errors:
                print(f"  {error}")

        else:

            print("Routing DRC passed.")

        filename = (
            f"build/full_adder_{strategy}.nbt"
        )

        export_structure(
            layout=trial_layout,
            filename=filename,
            reference_structure=(
                "cells/structures/java_26_3/not_01.nbt"
            )
        )

        summaries.append({
            "strategy": strategy,
            "routed": len(result.routed_nets),
            "failed": len(result.failed_nets),
            "dust": result.total_dust,
            "repeaters": result.total_repeaters,
            "errors": len(errors),
            "time": elapsed
        })

    print("\n" + "=" * 50)
    print("STRATEGY COMPARISON")

    for summary in summaries:

        print(f"\n{summary['strategy']}")

        for key, value in summary.items():

            if key != "strategy":
                print(f"  {key}: {value}")


if __name__ == "__main__":
    main()