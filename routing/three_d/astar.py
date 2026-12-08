import heapq

from itertools import count
from functools import lru_cache

from cells.cell import Position
from synthesis.netlist import BitID

from routing.routing_grid import RoutingGrid
from routing.astar import reconstruct_path

from .settings import Routing3DSettings

from .geometry import (
    neighbors_3d,
    is_vertical_transition
)

from .rules import (
    can_place_wire_3d,
    can_route_transition
)

from .path_geometry import can_extend_path

from .path_geometry import (
    can_extend_path,
    build_path_geometry
)

def heuristic_3d(
    current: Position,
    goal: Position,
    settings: Routing3DSettings
) -> int:

    dx = abs(current[0] - goal[0])
    dy = abs(current[1] - goal[1])
    dz = abs(current[2] - goal[2])

    horizontal = dx + dz

    minimum_moves = max(horizontal, dy)

    return (
        minimum_moves * settings.horizontal_cost
        + dy * (
            settings.vertical_cost
            - settings.horizontal_cost
        )
    )


def movement_cost(
    current: Position,
    following: Position,
    settings: Routing3DSettings
) -> int:

    if is_vertical_transition(
        current,
        following
    ):
        return settings.vertical_cost

    return settings.horizontal_cost

def find_path_3d(
    grid: RoutingGrid,
    start: Position,
    goal: Position,
    net_id: BitID,
    settings: Routing3DSettings | None = None,
    allow_vertical: bool = True,
    position_check=None,
    transition_check=None,
    check_path_geometry: bool = True
) -> list[Position] | None:

    if settings is None:
        settings = Routing3DSettings()

    if not (
        0 < settings.horizontal_cost
        <= settings.vertical_cost
    ):
        raise ValueError("Invalid movement costs.")

    # Default position legality.
    if position_check is None:

        position_check = lambda position: (
            can_place_wire_3d(
                grid,
                position,
                net_id,
                settings
            )
        )

    # Default transition legality.
    if transition_check is None:

        transition_check = lambda current, following: (
            can_route_transition(
                grid,
                current,
                following,
                net_id,
                settings,
                position_validated=True
            )
        )

    # Cache position legality for this search only.
    position_check = lru_cache(
        maxsize=None
    )(position_check)

    if not position_check(start):

        print(
            f"[A*] Net {net_id}: "
            f"Blocked start {start}"
        )

        return None

    if not position_check(goal):

        print(
            f"[A*] Net {net_id}: "
            f"Blocked goal {goal}"
        )

        return None

    queue = []
    tie_breaker = count()

    heapq.heappush(
        queue,
        (
            settings.heuristic_weight
            * heuristic_3d(start, goal, settings),
            next(tie_breaker),
            0,
            start
        )
    )

    came_from = {}

    g_score = {
        start: 0
    }

    expanded = 0
    infinity = float("inf")

    rejected_cost = 0
    rejected_position = 0
    rejected_transition = 0
    rejected_geometry = 0

    closest_position = start

    closest_distance = heuristic_3d(
        start,
        goal,
        settings
    )

    while queue:

        _, _, current_cost, current = (
            heapq.heappop(queue)
        )

        # Ignore outdated queue entries.
        if current_cost != g_score[current]:
            continue

        expanded += 1

        distance = heuristic_3d(
            current,
            goal,
            settings
        )

        if distance < closest_distance:

            closest_distance = distance

            closest_position = current

        if expanded > settings.max_search_expansions:

            print(f"\n[A* FAILURE] Net {net_id}")

            print(f"  Start: {start}")
            print(f"  Goal: {goal}")

            print("  Reason: Search budget exceeded")

            print(f"  Expanded nodes: {expanded}")
            print(f"  Closest position: {closest_position}")
            print(f"  Remaining heuristic: {closest_distance}")

            print(f"  Cost rejections: {rejected_cost}")
            print(f"  Position rejections: {rejected_position}")
            print(f"  Transition rejections: {rejected_transition}")
            print(f"  Geometry rejections: {rejected_geometry}")

            return None

        # Destination reached.
        if current == goal:

            return reconstruct_path(
                came_from,
                current
            )

        # Reconstruct tentative path geometry.
        current_path = None
        geometry = None

        if check_path_geometry:

            current_path = reconstruct_path(
                came_from,
                current
            )

            geometry = build_path_geometry(
                current_path
            )

        for neighbor in neighbors_3d(current):

            # Restrict movement in planar mode.
            if not allow_vertical:

                if neighbor[1] != current[1]:
                    continue

            # Calculate movement cost first.
            tentative_cost = (
                current_cost
                + movement_cost(
                    current,
                    neighbor,
                    settings
                )
            )

            # Reject non-improving paths before
            # performing expensive legality checks.
            if tentative_cost >= g_score.get(
                neighbor,
                infinity
            ):

                rejected_cost += 1

                continue

            if not position_check(neighbor):

                rejected_position += 1

                continue

            if not transition_check(
                current,
                neighbor
            ):

                rejected_transition += 1

                continue

            if check_path_geometry:

                if not can_extend_path(
                    current_path,
                    neighbor,
                    geometry
                ):

                    rejected_geometry += 1

                    continue
            # Register the improved path.
            came_from[neighbor] = current

            g_score[neighbor] = tentative_cost

            priority = (
                tentative_cost
                + settings.heuristic_weight
                * heuristic_3d(
                    neighbor,
                    goal,
                    settings
                )
            )

            heapq.heappush(
                queue,
                (
                    priority,
                    next(tie_breaker),
                    tentative_cost,
                    neighbor
                )
            )

    print(f"\n[A* FAILURE] Net {net_id}")

    print(f"  Start: {start}")
    print(f"  Goal: {goal}")

    print("  Reason: Queue exhausted")

    print(f"  Expanded nodes: {expanded}")
    print(f"  Closest position: {closest_position}")
    print(f"  Remaining heuristic: {closest_distance}")

    print(f"  Cost rejections: {rejected_cost}")
    print(f"  Position rejections: {rejected_position}")
    print(f"  Transition rejections: {rejected_transition}")
    print(f"  Geometry rejections: {rejected_geometry}")

    return None