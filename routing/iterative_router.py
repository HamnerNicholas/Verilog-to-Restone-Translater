from copy import deepcopy
from dataclasses import dataclass
import random
import time

from physical.layout import PhysicalLayout

from routing.routing_grid import RoutingGrid

from routing.global_router import (
    RoutingResult,
    route_all_nets
)

from routing.three_d.settings import Routing3DSettings

from routing.three_d.validation import (
    validate_routing_3d
)


@dataclass
class RoutingAttempt:

    order: list
    layout: PhysicalLayout
    grid: RoutingGrid
    result: RoutingResult
    errors: list[str]
    elapsed: float

    @property
    def success(self) -> bool:

        return (
            self.result.success
            and not self.errors
        )

    @property
    def score(self) -> tuple:

        return (
            bool(self.errors),
            len(self.result.failed_nets),
            self.result.total_repeaters,
            self.result.total_dust
        )

def evaluate_order(
    base_layout,
    base_grid,
    routing_nets,
    order,
    settings
) -> RoutingAttempt:

    layout = deepcopy(base_layout)
    grid = deepcopy(base_grid)

    start = time.perf_counter()

    result = route_all_nets(
        layout,
        grid,
        routing_nets,
        routing_mode="3d",
        routing_settings=settings,
        net_order=order
    )

    errors = validate_routing_3d(
        layout,
        grid,
        result,
        settings
    )

    return RoutingAttempt(
        order=list(order),
        layout=layout,
        grid=grid,
        result=result,
        errors=errors,
        elapsed=time.perf_counter() - start
    )

def promote_failed_nets(
    order,
    failed_nets
):

    failed = set(failed_nets)

    return (
        [n for n in order if n in failed]
        + [n for n in order if n not in failed]
    )

def mutate_order(order, rng):

    candidate = list(order)

    if len(candidate) < 2:
        return candidate

    a, b = rng.sample(
        range(len(candidate)),
        2
    )

    candidate[a], candidate[b] = (
        candidate[b],
        candidate[a]
    )

    return candidate

def iterative_route(
    layout,
    grid,
    routing_nets,
    initial_order,
    settings: Routing3DSettings,
    max_attempts: int = 20,
    seed: int = 42
) -> RoutingAttempt:

    if max_attempts < 1:
        raise ValueError("Invalid attempt count.")

    rng = random.Random(seed)

    order = list(initial_order)

    visited = set()

    best = None

    start = time.perf_counter()

    for iteration in range(max_attempts):

        key = tuple(order)

        # Avoid repeating previously evaluated orders.
        retries = 0

        while key in visited:

            order = mutate_order(order, rng)
            key = tuple(order)

            retries += 1

            if retries >= 100:
                break

        if key in visited:
            break

        visited.add(key)

        print("\n" + "=" * 50)

        print(
            f"ITERATIVE ROUTING ATTEMPT "
            f"{iteration + 1}/{max_attempts}"
        )

        print(f"Order: {order}")

        candidate = evaluate_order(
            layout,
            grid,
            routing_nets,
            order,
            settings
        )

        print(f"\nScore: {candidate.score}")

        print(
            f"Failed nets: "
            f"{list(candidate.result.failed_nets)}"
        )

        print(f"Time: {candidate.elapsed:.3f}s")

        if (
            best is None
            or candidate.score < best.score
        ):

            best = candidate

            print("NEW BEST ROUTING SOLUTION")

        if candidate.success:

            print("\nCOMPLETE ROUTING ACHIEVED")
            break

        # Prioritize nets that failed in this attempt.
        next_order = promote_failed_nets(
            order,
            candidate.result.failed_nets
        )

        # Explore another ordering if necessary.
        if tuple(next_order) in visited:

            next_order = mutate_order(
                next_order,
                rng
            )

        order = next_order

    print("\nITERATIVE ROUTING SUMMARY")

    print(f"Unique attempts: {len(visited)}")

    print(
        f"Total routing time: "
        f"{time.perf_counter() - start:.3f}s"
    )

    print(f"Best order: {best.order}")
    print(f"Best score: {best.score}")
    print(f"Complete routing: {best.success}")

    return best