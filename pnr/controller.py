from copy import deepcopy
import time

from mapping.mapped_netlist import MappedNetlist

from placement.placer import (
    place_netlist,
    validate_placement
)

from placement.candidates import (
    get_stage_order,
    generate_candidates
)

from placement.io_candidates import (
    get_io_order,
    generate_io_candidates
)

from placement.cost import evaluate_placement

from physical.assembler import assemble_layout
from physical.io_placer import place_io

from routing.endpoints import build_routing_nets
from routing.routing_grid import build_routing_grid

from routing.global_router import route_all_nets
from routing.validation import validate_routing

from .settings import PnRSettings
from .result import PnRCandidate, PnRResult

def prepare_candidate(
    mapped,
    stage_order,
    settings,
    input_order=None,
    output_order=None
):

    trial_mapped = deepcopy(mapped)

    placed = place_netlist(
        trial_mapped,
        settings.placement,
        stage_order=stage_order
    )

    layout, grid, routing_nets, cost = (
        prepare_routing(
            placed,
            input_order=input_order,
            output_order=output_order
        )
    )

    return (
        placed,
        layout,
        grid,
        routing_nets,
        cost
    )

def place_and_route(
    mapped: MappedNetlist,
    settings: PnRSettings | None = None
) -> PnRResult:

    if settings is None:
        settings = PnRSettings()

    result = PnRResult()

    groups = get_stage_order(mapped)

    candidates = generate_candidates(
        groups,
        max_candidates=settings.max_candidates
    )

    if settings.optimize_io:

        io_candidates = list(
            generate_io_candidates(
                mapped,
                max_candidates=settings.max_io_candidates
            )
        )

    else:

        io_candidates = [
            get_io_order(mapped)
        ]

    for candidate_id, stage_order in enumerate(
        candidates
    ):

        for io_id, io_order in enumerate(
            io_candidates
        ):

            input_order, output_order = io_order

            (
                placed,
                base_layout,
                base_grid,
                routing_nets,
                cost
            ) = prepare_candidate(
                mapped,
                stage_order,
                settings,
                input_order=input_order,
                output_order=output_order
            )

            print("\n" + "=" * 50)

            print(f"Placement: {candidate_id}")
            print(f"I/O candidate: {io_id}")
            print(f"Inputs: {input_order}")
            print(f"Outputs: {output_order}")
            print(f"HPWL: {cost.total_hpwl}")

            for strategy in settings.routing_strategies:

                layout = deepcopy(base_layout)
                grid = deepcopy(base_grid)

                start = time.perf_counter()

                routing_result = route_all_nets(
                    layout,
                    grid,
                    routing_nets,
                    strategy=strategy
                )

                drc_errors = validate_routing(
                    layout,
                    grid,
                    routing_result
                )

                elapsed = time.perf_counter() - start

                candidate = PnRCandidate(
                    candidate_id=candidate_id,
                    strategy=strategy,
                    placed=placed,
                    layout=layout,
                    grid=grid,
                    placement_cost=cost,
                    routing_result=routing_result,
                    drc_errors=drc_errors,
                    elapsed=elapsed,
                    io_candidate_id=io_id,
                    input_order=input_order.copy(),
                    output_order=output_order.copy()
                )

                result.candidates.append(candidate)

                print("\nCANDIDATE RESULT")

                print(
                    f"Routed: "
                    f"{len(routing_result.routed_nets)}"
                    f"/{len(routing_nets)}"
                )

                print(f"Score: {candidate.score}")

                if (
                    settings.stop_on_success
                    and candidate.success
                ):
                    return result

    return result

def prepare_routing(
    placed,
    input_order=None,
    output_order=None
):

    errors = validate_placement(placed)

    if errors:
        raise ValueError("\n".join(errors))

    layout = assemble_layout(placed)

    external_endpoints = place_io(
        placed,
        layout,
        input_order=input_order,
        output_order=output_order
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

    cost = evaluate_placement(
        routing_nets,
        layout.dimensions
    )

    return (
        layout,
        grid,
        routing_nets,
        cost
    )