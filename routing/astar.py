import heapq

from itertools import count

from cells.cell import Position
from synthesis.netlist import BitID

from .routing_grid import RoutingGrid

from .routing_rules import (
    horizontal_neighbors,
    can_place_wire
)


def manhattan_distance(
    a: Position,
    b: Position
) -> int:

    return sum(
        abs(a[i] - b[i])
        for i in range(3)
    )


def reconstruct_path(
    came_from,
    current
) -> list[Position]:

    path = [current]

    while current in came_from:

        current = came_from[current]

        path.append(current)

    path.reverse()

    return path


def find_path(
    grid: RoutingGrid,
    start: Position,
    goal: Position,
    net_id: BitID,
    legality_check=None
) -> list[Position] | None:

    if legality_check is None:

        legality_check = lambda position: (
            can_place_wire(
                grid,
                position,
                net_id
            )
        )

    if not legality_check(start):
        return None

    if not legality_check(goal):
        return None
    
    queue = []

    tie_breaker = count()

    heapq.heappush(
        queue,
        (
            manhattan_distance(start, goal),
            next(tie_breaker),
            0,
            start
        )
    )

    came_from = {}

    g_score = {
        start: 0
    }

    while queue:

        _, _, current_cost, current = (
            heapq.heappop(queue)
        )

        # Ignore outdated queue entries.
        if current_cost != g_score[current]:
            continue

        if current == goal:

            return reconstruct_path(
                came_from,
                current
            )

        for neighbor in horizontal_neighbors(current):

            if not legality_check(neighbor):
                continue

            tentative_cost = current_cost + 1

            if tentative_cost >= g_score.get(
                neighbor,
                float("inf")
            ):
                continue

            came_from[neighbor] = current

            g_score[neighbor] = tentative_cost

            estimated_cost = (
                tentative_cost
                + manhattan_distance(neighbor, goal)
            )

            heapq.heappush(
                queue,
                (
                    estimated_cost,
                    next(tie_breaker),
                    tentative_cost,
                    neighbor
                )
            )

    return None