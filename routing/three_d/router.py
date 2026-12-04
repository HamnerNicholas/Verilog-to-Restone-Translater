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

def find_branch_path_3d(
    grid: RoutingGrid,
    routed_net: RoutedNet,
    goal: Position,
    settings: Routing3DSettings | None = None
):

    if settings is None:
        settings = Routing3DSettings()

    candidates = sorted(
        (
            wire
            for wire in routed_net.wires.values()
            if not wire.is_repeater
            and wire.signal_strength > 1
        ),
        key=lambda wire: (
            heuristic_3d(
                wire.position,
                goal,
                settings
            ),
            -wire.signal_strength
        )
    )

    candidates = candidates[
        :settings.max_branch_candidates
    ]

    best = None
    best_cost = float("inf")

    diagnostics = {
        "candidates": len(candidates),
        "no_path": 0,
        "junction_contact": 0,
        "signal_failure": 0,
        "valid_paths": 0
    }

    for wire in candidates:

        junction = wire.position

        path = find_path_3d(
            grid,
            junction,
            goal,
            routed_net.net_id,
            settings,

            position_check=lambda position: (
                can_place_branch_wire_3d(
                    grid,
                    position,
                    routed_net.net_id,
                    junction,
                    settings
                )
            ),

            transition_check = lambda current, following: (
                can_route_branch_transition(
                    grid,
                    current,
                    following,
                    routed_net.net_id,
                    junction,
                    settings,
                    position_validated=True
                )
            )
        )

        if path is None:

            diagnostics["no_path"] += 1

            print(f"{junction}: A* failed")

            continue

        print(
            f"{junction}: A* found "
            f"{len(path)} positions"
        )

        # Reject unintended connections
        # back to the original junction.
        conflicts = [
            position
            for position in path[2:]
            if position in electrical_neighbors(junction)
        ]

        if conflicts:

            diagnostics["junction_contact"] += 1

            print(
                f"  Rejected: junction contact "
                f"at {conflicts}"
            )

            continue

        try:

            validate_path_geometry(
                grid,
                path,
                routed_net.net_id,
                settings,
                reuse_junction=True
            )
            
            repeaters = plan_repeaters(
                path,
                initial_strength=wire.signal_strength,
                forbidden={0}
            )

        except ValueError as error:

            diagnostics["signal_failure"] += 1

            print(f"  Rejected: {error}")

            continue

        diagnostics["valid_paths"] += 1

        cost = sum(
            movement_cost(a, b, settings)
            for a, b in zip(path, path[1:])
        )

        cost += 3 * len(repeaters)

        if cost < best_cost:

            best_cost = cost

            best = (
                path,
                repeaters,
                wire.signal_strength
            )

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