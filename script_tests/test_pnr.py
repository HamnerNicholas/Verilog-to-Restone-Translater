import time

from synthesis.netlist_parser import (
    parse_netlist,
    validate_netlist
)

from cells.library import CellLibrary

from mapping.technology_mapper import map_netlist

from placement.placer import PlacementSettings

from pnr.settings import PnRSettings
from pnr.controller import place_and_route

from export.structure_exporter import export_structure

from pnr.optimizer import optimize_placement

from pnr.annealing import simulated_annealing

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

    settings = PnRSettings(

        placement=PlacementSettings(
            channel_width=6,
            cell_spacing=5,
            margin=6
        ),

        routing_strategies=(
            "longest_first",
            "shortest_first",
            "fanout_first"
        ),

        max_candidates=100,

        optimize_io=True,

        max_io_candidates=100,

        stop_on_success=False
    )

    start = time.perf_counter()

    result = place_and_route(
        mapped,
        settings
    )

    elapsed = time.perf_counter() - start

    print("\n" + "=" * 60)
    print("P&R CANDIDATE RANKING")

    ranked = sorted(
        result.candidates,
        key=lambda candidate: candidate.score
    )

    for index, candidate in enumerate(ranked):

        routing = candidate.routing_result

        print(
            f"{index + 1:2}. "
            f"Placement {candidate.candidate_id} | "
            f"{candidate.strategy:15} | "
            f"Routed: {len(routing.routed_nets)}/"
            f"{len(routing.routed_nets) + len(routing.failed_nets)} | "
            f"Dust: {routing.total_dust} | "
            f"Repeaters: {routing.total_repeaters} | "
            f"DRC: {len(candidate.drc_errors)}"
        )

    initial = result.best

    print("\nINITIAL P&R SCORE")
    print(initial.score)

    best = optimize_placement(
        initial,
        max_iterations=10,
        step_sizes=(1, 2)
    )

    greedy_best = best

    best = simulated_annealing(
        greedy_best,
        iterations=300,
        initial_temperature=1500.0,
        cooling_rate=0.985,
        max_step=3,
        seed=42
    )

    print("\nOPTIMIZATION COMPARISON")
    print(f"Initial:   {initial.score}")
    print(f"Greedy:    {greedy_best.score}")
    print(f"Annealing: {best.score}")

    print("\nPLACEMENT OPTIMIZATION COMPARISON")
    print(f"Initial score:   {initial.score}")
    print(f"Optimized score: {best.score}")

    print("\nBEST P&R SOLUTION")

    print(f"Placement: {best.candidate_id}")
    print(f"Strategy: {best.strategy}")
    print(f"Score: {best.score}")
    print(f"HPWL: {best.placement_cost.total_hpwl}")

    print(
        f"Routed nets: "
        f"{len(best.routing_result.routed_nets)}"
    )

    print(
        f"Failed nets: "
        f"{len(best.routing_result.failed_nets)}"
    )

    print(f"Dimensions: {best.layout.dimensions}")
    print(f"Physical blocks: {len(best.layout.blocks)}")
    print(f"DRC errors: {len(best.drc_errors)}")

    print(f"Total attempts: {len(result.candidates)}")
    print(f"Total P&R time: {elapsed:.3f}s")
    print(f"Complete routing: {best.success}")

    print(f"I/O candidate: {best.io_candidate_id}")
    print(f"Input order: {best.input_order}")
    print(f"Output order: {best.output_order}")

    print("\nFINAL CELL POSITIONS")

    for name, instance in (
        best.placed.mapped_netlist.cells.items()
    ):

        print(
            f"{instance.physical_cell.name}: "
            f"{instance.origin}"
        )

    if best.routing_result.failed_nets:

        print("\nUNROUTED NETS")

        for net_id, reason in (
            best.routing_result.failed_nets.items()
        ):
            print(f"  Net {net_id}: {reason}")

    if best.drc_errors:

        print("\nExport blocked by DRC errors.")
        return

    filename = (
        "build/full_adder_pnr_complete.nbt"
        if best.success
        else "build/full_adder_pnr_partial.nbt"
    )

    export_structure(
        layout=best.layout,
        filename=filename,
        reference_structure=(
            "cells/structures/java_26_3/not_01.nbt"
        )
    )


if __name__ == "__main__":
    main()