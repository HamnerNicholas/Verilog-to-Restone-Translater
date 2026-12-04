import time

from placement.mutations import (
    translate_cell,
    generate_translation_mutations
)

from routing.global_router import route_all_nets
from routing.validation import validate_routing

from .controller import prepare_routing
from .result import PnRCandidate


def optimize_placement(
    initial: PnRCandidate,
    max_iterations: int = 10,
    step_sizes: tuple[int, ...] = (1, 2)
) -> PnRCandidate:

    best = initial
    attempts = 0

    for iteration in range(max_iterations):

        print(f"\nOPTIMIZATION ITERATION {iteration + 1}")
        print(f"Current score: {best.score}")

        improved = None

        for step in step_sizes:

            mutations = generate_translation_mutations(
                best.placed,
                step=step
            )

            for mutation in mutations:

                placed = translate_cell(
                    best.placed,
                    mutation
                )

                if placed is None:
                    continue

                try:

                    (
                        layout,
                        grid,
                        routing_nets,
                        cost
                    ) = prepare_routing(
                        placed,
                        input_order=best.input_order,
                        output_order=best.output_order
                    )

                except ValueError:
                    # Invalid I/O or pin accessibility.
                    continue

                start = time.perf_counter()

                routing = route_all_nets(
                    layout,
                    grid,
                    routing_nets,
                    strategy=best.strategy
                )

                errors = validate_routing(
                    layout,
                    grid,
                    routing
                )

                attempts += 1

                candidate = PnRCandidate(
                    candidate_id=best.candidate_id,
                    strategy=best.strategy,
                    placed=placed,
                    layout=layout,
                    grid=grid,
                    placement_cost=cost,
                    routing_result=routing,
                    drc_errors=errors,
                    elapsed=time.perf_counter() - start,
                    io_candidate_id=best.io_candidate_id,
                    input_order=best.input_order.copy(),
                    output_order=best.output_order.copy()
                )

                if candidate.score >= best.score:
                    continue

                if (
                    improved is None
                    or candidate.score < improved.score
                ):

                    improved = candidate

                    print("\nIMPROVEMENT FOUND")
                    print(f"Mutation: {mutation}")
                    print(f"Score: {candidate.score}")

        if improved is None:

            print("No improving mutation found.")
            break

        best = improved

        print(f"Accepted score: {best.score}")

        if best.success:

            print("Complete routing achieved.")
            break

    print(f"\nMutation routing attempts: {attempts}")

    return best