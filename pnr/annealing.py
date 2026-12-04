import math
import random
import time

from placement.mutations import (
    CellTranslation,
    translate_cell
)

from routing.global_router import route_all_nets
from routing.validation import validate_routing

from .controller import prepare_routing
from .result import PnRCandidate


def annealing_cost(candidate: PnRCandidate) -> float:

    routing = candidate.routing_result

    return (
        10000 * len(candidate.drc_errors)
        + 1000 * len(routing.failed_nets)
        + 10 * routing.total_repeaters
        + routing.total_dust
        + 0.1 * candidate.placement_cost.total_hpwl
    )

def random_mutation(
    candidate: PnRCandidate,
    rng: random.Random,
    max_step: int = 3
) -> CellTranslation:

    names = sorted(
        candidate.placed.mapped_netlist.cells
    )

    name = rng.choice(names)

    step = rng.randint(1, max_step)

    offset = rng.choice([
        (step, 0, 0),
        (-step, 0, 0),
        (0, 0, step),
        (0, 0, -step)
    ])

    return CellTranslation(
        cell_name=name,
        offset=offset
    )

def evaluate_mutation(
    current: PnRCandidate,
    placed,
    strategy: str,
    input_order,
    output_order
) -> PnRCandidate | None:

    try:

        layout, grid, nets, cost = prepare_routing(
            placed,
            input_order=input_order,
            output_order=output_order
        )

    except ValueError:
        return None

    start = time.perf_counter()

    routing = route_all_nets(
        layout,
        grid,
        nets,
        strategy=strategy
    )

    errors = validate_routing(
        layout,
        grid,
        routing
    )

    return PnRCandidate(
        candidate_id=current.candidate_id,
        strategy=strategy,
        placed=placed,
        layout=layout,
        grid=grid,
        placement_cost=cost,
        routing_result=routing,
        drc_errors=errors,
        elapsed=time.perf_counter() - start,
        io_candidate_id=current.io_candidate_id,
        input_order=list(input_order),
        output_order=list(output_order)
    )

def swap_io(order, rng):

    result = list(order)

    if len(result) < 2:
        return result

    a, b = rng.sample(
        range(len(result)),
        2
    )

    result[a], result[b] = (
        result[b],
        result[a]
    )

    return result

def simulated_annealing(
    initial: PnRCandidate,
    iterations: int = 300,
    initial_temperature: float = 1500.0,
    cooling_rate: float = 0.985,
    max_step: int = 3,
    seed: int = 42
) -> PnRCandidate:

    if iterations < 1:
        raise ValueError("Invalid iteration count.")

    if initial_temperature <= 0:
        raise ValueError("Invalid temperature.")

    if not 0 < cooling_rate < 1:
        raise ValueError("Invalid cooling rate.")

    rng = random.Random(seed)

    current = initial
    best = initial

    temperature = initial_temperature

    accepted = 0
    accepted_worse = 0
    evaluated = 0

    strategies = (
        "longest_first",
        "shortest_first",
        "fanout_first"
    )

    for iteration in range(iterations):

        placed = current.placed

        input_order = current.input_order.copy()
        output_order = current.output_order.copy()

        strategy = current.strategy

        mutation_type = rng.random()

        # Cell translation.
        if mutation_type < 0.7:

            mutation = random_mutation(
                current,
                rng,
                max_step
            )

            placed = translate_cell(
                current.placed,
                mutation
            )

        # Input permutation.
        elif mutation_type < 0.8:

            input_order = swap_io(
                input_order,
                rng
            )

        # Output permutation.
        elif mutation_type < 0.9:

            output_order = swap_io(
                output_order,
                rng
            )

        # Routing strategy mutation.
        else:

            strategy = rng.choice(strategies)

        if placed is None:

            temperature *= cooling_rate
            continue

        candidate = evaluate_mutation(
            current,
            placed,
            strategy,
            input_order,
            output_order
        )

        if candidate is None:

            temperature *= cooling_rate
            continue

        evaluated += 1

        # Never accept a known DRC violation.
        if candidate.drc_errors:

            temperature *= cooling_rate
            continue

        delta = (
            annealing_cost(candidate)
            - annealing_cost(current)
        )

        accept = delta <= 0

        if not accept:

            probability = math.exp(
                -delta / max(temperature, 1e-9)
            )

            accept = rng.random() < probability

        if accept:

            current = candidate

            accepted += 1

            if delta > 0:
                accepted_worse += 1

        # Retain the best actual routing result.
        if candidate.score < best.score:

            best = candidate

            print("\nNEW BEST SOLUTION")
            print(f"Iteration: {iteration + 1}")
            print(f"Temperature: {temperature:.2f}")
            print(f"Score: {best.score}")
            print(f"Strategy: {best.strategy}")
            print(f"Inputs: {best.input_order}")
            print(f"Outputs: {best.output_order}")

        if (iteration + 1) % 25 == 0:

            print("\nANNEALING PROGRESS")

            print(
                f"Iteration: "
                f"{iteration + 1}/{iterations}"
            )

            print(f"Temperature: {temperature:.2f}")
            print(f"Current score: {current.score}")
            print(f"Best score: {best.score}")

        if best.success:

            print("\nComplete routing achieved.")
            break

        temperature *= cooling_rate

    print("\nANNEALING SUMMARY")

    print(f"Evaluated candidates: {evaluated}")
    print(f"Accepted mutations: {accepted}")
    print(f"Accepted worse mutations: {accepted_worse}")
    print(f"Initial score: {initial.score}")
    print(f"Final best score: {best.score}")

    return best