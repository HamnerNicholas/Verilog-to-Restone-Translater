from cells.cell import Position

from routing.routing_grid import RoutingGrid

from routing.routed_netlist import RoutedNet

from routing.signal import plan_repeaters

from .astar import (
    find_path_3d,
    heuristic_3d,
    movement_cost
)

from .settings import Routing3DSettings

from .rules import (
    can_place_branch_wire_3d,
    can_route_branch_transition,
    electrical_neighbors
)

from physical.layout import PhysicalLayout

from routing.endpoints import RoutingNet

from routing.router import register_path

from .materializer import (
    materialize_route_3d,
    update_net_connections_3d,
    validate_path_geometry
)

from .geometry import neighbors_3d

def get_branch_exits(
    grid: RoutingGrid,
    junction: Position,
    net_id: BitID,
    settings: Routing3DSettings
) -> list[Position]:

    exits = []

    for neighbor in neighbors_3d(junction):

        if not can_place_branch_wire_3d(
            grid,
            neighbor,
            net_id,
            junction,
            settings
        ):
            continue

        if not can_route_branch_transition(
            grid,
            junction,
            neighbor,
            net_id,
            junction,
            settings,
            position_validated=True
        ):
            continue

        exits.append(neighbor)

    return exits

def find_branch_path_3d(
    grid: RoutingGrid,
    routed_net: RoutedNet,
    goal: Position,
    settings: Routing3DSettings | None = None
):

    if settings is None:
        settings = Routing3DSettings()

    net_id = routed_net.net_id

    if routed_net.net_id == 17:

        print("\nNET 17 OBSTRUCTION ANALYSIS")

        for z in range(14, 19):

            for y in range(0, 3):

                debug_grid_position(
                    grid,
                    (22, y, z)
                )

    # =========================================
    # BRANCH CANDIDATE GENERATION
    # =========================================

    candidates = []

    diagnostics = {
        "total_wires": len(routed_net.wires),
        "eligible_wires": 0,
        "trapped_junctions": 0,
        "accessible_junctions": 0,
        "candidates": 0,
        "no_path": 0,
        "junction_contact": 0,
        "geometry_failure": 0,
        "signal_failure": 0,
        "valid_paths": 0
    }

    for wire in routed_net.wires.values():

        # Repeaters cannot serve as junctions.
        if wire.is_repeater:
            continue

        if wire.signal_strength <= 1:
            continue

        diagnostics["eligible_wires"] += 1

        junction = wire.position

        # Check immediate junction accessibility.
        exits = get_branch_exits(
            grid,
            junction,
            net_id,
            settings
        )

        if not exits:

            diagnostics["trapped_junctions"] += 1

            continue

        diagnostics["accessible_junctions"] += 1

        # Estimated distance to destination.
        distance = heuristic_3d(
            junction,
            goal,
            settings
        )

        # Prefer junctions with more remaining
        # redstone signal strength.
        signal_penalty = (
            15 - wire.signal_strength
        )

        # Prefer junctions with multiple legal
        # outgoing transitions.
        escape_bonus = len(exits)

        score = (
            distance

            + settings.branch_signal_weight
            * signal_penalty

            - settings.branch_escape_weight
            * escape_bonus
        )

        candidates.append(
            (
                score,
                distance,
                wire
            )
        )

    # =========================================
    # RANK ACCESSIBLE JUNCTIONS
    # =========================================

    candidates.sort(
        key=lambda candidate: (
            candidate[0],
            candidate[1],
            -candidate[2].signal_strength
        )
    )

    candidates = candidates[
        :settings.max_branch_candidates
    ]

    diagnostics["candidates"] = len(
        candidates
    )

    best = None

    best_cost = float("inf")

    # =========================================
    # SEARCH CANDIDATE JUNCTIONS
    # =========================================

    for score, distance, wire in candidates:

        junction = wire.position

        print(
            f"Junction {junction}: "
            f"score={score:.2f}, "
            f"distance={distance}, "
            f"signal={wire.signal_strength}"
        )

        if net_id == 17:

            debug_goal_access(
                grid,
                goal,
                junction,
                net_id,
                settings
            )

        path = find_path_3d(
            grid,
            junction,
            goal,
            net_id,
            settings,

            position_check=lambda position: (
                can_place_branch_wire_3d(
                    grid,
                    position,
                    net_id,
                    junction,
                    settings
                )
            ),

            transition_check=lambda current, following: (
                can_route_branch_transition(
                    grid,
                    current,
                    following,
                    net_id,
                    junction,
                    settings,
                    position_validated=True
                )
            )
        )

        if path is None:

            diagnostics["no_path"] += 1

            print(f"  A* failed")

            continue

        print(
            f"  A* found "
            f"{len(path)} positions"
        )

        # =====================================
        # VALIDATE JUNCTION CONTACT
        # =====================================

        junction_neighbors = set(
            electrical_neighbors(junction)
        )

        conflicts = [

            position

            for position in path[2:]

            if position in junction_neighbors
        ]

        if conflicts:

            diagnostics["junction_contact"] += 1

            print(
                f"  Rejected: junction contact "
                f"at {conflicts}"
            )

            continue

        # =====================================
        # VALIDATE PATH GEOMETRY
        # =====================================

        try:

            validate_path_geometry(
                grid,
                path,
                net_id,
                settings,
                reuse_junction=True
            )

        except ValueError as error:

            diagnostics["geometry_failure"] += 1

            print(
                f"  Geometry rejected: {error}"
            )

            continue

        # =====================================
        # PLAN SIGNAL REGENERATION
        # =====================================

        try:

            repeaters = plan_repeaters(
                path,
                initial_strength=wire.signal_strength,
                forbidden={0}
            )

        except ValueError as error:

            diagnostics["signal_failure"] += 1

            print(
                f"  Signal rejected: {error}"
            )

            continue

        diagnostics["valid_paths"] += 1

        # =====================================
        # CALCULATE ACTUAL ROUTE COST
        # =====================================

        cost = sum(

            movement_cost(a, b, settings)

            for a, b in zip(
                path,
                path[1:]
            )
        )

        cost += 3 * len(repeaters)

        print(
            f"  Valid branch: "
            f"cost={cost}, "
            f"repeaters={len(repeaters)}"
        )

        if cost < best_cost:

            best_cost = cost

            best = (
                path,
                repeaters,
                wire.signal_strength
            )

    # =========================================
    # DIAGNOSTIC SUMMARY
    # =========================================

    print("\nBRANCH SEARCH DIAGNOSTICS")

    for name, value in diagnostics.items():

        print(f"  {name}: {value}")

    return best

def route_net_3d(
    layout: PhysicalLayout,
    grid: RoutingGrid,
    net: RoutingNet,
    settings: Routing3DSettings | None = None
) -> RoutedNet:

    if settings is None:
        settings = Routing3DSettings()

    routed = RoutedNet(
        net_id=net.net_id
    )

    if not net.sinks:
        return routed

    # Prioritize nearby destinations.
    sinks = sorted(
        net.sinks,
        key=lambda sink: heuristic_3d(
            net.source.access,
            sink.access,
            settings
        )
    )

    # -------------------------
    # Route initial destination.
    # -------------------------

    first_sink = sinks[0]

    path = find_path_3d(
        grid,
        net.source.access,
        first_sink.access,
        net.net_id,
        settings
    )

    if path is None:

        raise RuntimeError(
            f"No initial 3D route for net {net.net_id}"
        )

    repeaters = plan_repeaters(path)

    materialize_route_3d(
        layout,
        grid,
        path,
        net.net_id,
        settings,
        repeater_indices=repeaters
    )

    register_path(
        routed,
        path,
        repeaters
    )

    routed.connected_sinks.append(first_sink)

    # -------------------------
    # Route additional branches.
    # -------------------------

    for sink in sinks[1:]:

        if sink.access in routed.wires:

            wire = routed.wires[sink.access]

            if wire.is_repeater:
                raise ValueError(
                    "Sink access occupied by repeater."
                )

            routed.connected_sinks.append(sink)
            continue

        result = find_branch_path_3d(
            grid,
            routed,
            sink.access,
            settings
        )

        if result is None:

            raise RuntimeError(
                f"No 3D branch for net {net.net_id} "
                f"to {sink.owner}.{sink.pin}"
            )

        path, repeaters, strength = result

        materialize_route_3d(
            layout,
            grid,
            path,
            net.net_id,
            settings,
            initial_strength=strength,
            reuse_junction=True,
            repeater_indices=repeaters
        )

        register_path(
            routed,
            path,
            repeaters,
            initial_strength=strength,
            reuse_junction=True
        )

        routed.connected_sinks.append(sink)

    # Generate the complete electrical tree.
    update_net_connections_3d(
        layout,
        net,
        routed
    )

    return routed

def debug_goal_access(
    grid: RoutingGrid,
    goal: Position,
    junction: Position,
    net_id: BitID,
    settings: Routing3DSettings
):

    print("\nGOAL ACCESS DIAGNOSTICS")
    print(f"Net: {net_id}")
    print(f"Goal: {goal}")
    print(f"Junction: {junction}")

    valid_predecessors = []

    for neighbor in neighbors_3d(goal):

        position_valid = can_place_branch_wire_3d(
            grid,
            neighbor,
            net_id,
            junction,
            settings
        )

        transition_valid = False

        if position_valid:

            transition_valid = (
                can_route_branch_transition(
                    grid,
                    neighbor,
                    goal,
                    net_id,
                    junction,
                    settings
                )
            )

        print(
            f"  {neighbor}: "
            f"position={position_valid}, "
            f"transition={transition_valid}"
        )

        if position_valid and transition_valid:

            valid_predecessors.append(neighbor)

    print(
        f"Legal predecessors: "
        f"{len(valid_predecessors)}"
    )

    return valid_predecessors

def debug_grid_position(
    grid: RoutingGrid,
    position: Position
):

    print(f"\nPosition: {position}")

    print(f"  In bounds: {grid.in_bounds(position)}")

    print(f"  Occupied: {position in grid.occupied}")

    print(f"  Reserved: {position in grid.reserved}")

    print(f"  Keepout: {position in grid.keepout}")

    print(f"  Routed: {grid.routed.get(position)}")

    print(
        f"  Route support: "
        f"{grid.route_supports.get(position)}"
    )

    print(
        f"  Reserved air: "
        f"{position in grid.reserved_air}"
    )

    print(
        f"  Pin access: "
        f"{grid.pin_access.get(position)}"
    )

    print(
        f"  Escape owner: "
        f"{grid.escape_channels.get(position)}"
    )