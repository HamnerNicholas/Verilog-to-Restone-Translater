from copy import deepcopy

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

from placement.candidates import (
    get_stage_order,
    count_candidates,
    generate_candidates
)

from placement.cost import evaluate_placement

from physical.assembler import assemble_layout
from physical.io_placer import place_io

from routing.endpoints import build_routing_nets
from routing.routing_grid import build_routing_grid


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

    groups = get_stage_order(mapped)

    print("PLACEMENT CANDIDATE TEST")

    print(
        f"Possible candidates: "
        f"{count_candidates(groups)}"
    )

    results = []

    for index, candidate in enumerate(
        generate_candidates(groups)
    ):

        # Every candidate gets independent
        # cell placement data.
        trial_mapped = deepcopy(mapped)

        placed = place_netlist(
            trial_mapped,
            PlacementSettings(
                channel_width=6,
                cell_spacing=5,
                margin=6
            ),
            stage_order=candidate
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

        # Verify routing access remains valid.
        build_routing_grid(
            placed,
            layout,
            routing_nets
        )

        cost = evaluate_placement(
            routing_nets,
            layout.dimensions
        )

        print(f"\nCandidate {index}")

        for stage, names in candidate.items():

            print(f"  Stage {stage}:")

            for name in names:

                instance = trial_mapped.cells[name]

                print(
                    f"    {instance.physical_cell.name}"
                    f" at {instance.origin}"
                )

        print(
            f"  Manhattan: {cost.total_manhattan}"
        )

        print(f"  HPWL: {cost.total_hpwl}")

        results.append((
            index,
            cost,
            candidate
        ))

    ranked = sorted(
        results,
        key=lambda result: (
            result[1].total_hpwl,
            result[1].total_manhattan
        )
    )

    print("\nCANDIDATE RANKING")

    for index, cost, _ in ranked:

        print(
            f"Candidate {index}: "
            f"HPWL={cost.total_hpwl}, "
            f"Manhattan={cost.total_manhattan}"
        )

    print(
        f"\nBest estimated placement: "
        f"Candidate {ranked[0][0]}"
    )


if __name__ == "__main__":
    main()