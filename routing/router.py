from cells.cell import Position

from .astar import (
    find_path,
    manhattan_distance
)

from .routing_rules import (
    can_place_branch_wire,
    horizontal_neighbors
)

from .routing_grid import RoutingGrid

from .routed_netlist import RoutedNet

from .signal import plan_repeaters

from physical.layout import PhysicalLayout

from .endpoints import RoutingNet

from .routed_netlist import RoutedWire

from .signal import calculate_signal_strengths

from .materializer import (
    materialize_route,
    update_net_connections
)

def find_branch_path(
    grid: RoutingGrid,
    routed_net: RoutedNet,
    goal: Position
):

    candidates = sorted(
        (
            wire
            for wire in routed_net.wires.values()
            if not wire.is_repeater
            and wire.signal_strength > 1
        ),
        key=lambda wire: (
            manhattan_distance(
                wire.position,
                goal
            ),
            -wire.signal_strength
        )
    )

    best = None
    best_cost = float("inf")

    for wire in candidates:

        junction = wire.position

        path = find_path(
            grid,
            junction,
            goal,
            routed_net.net_id,
            legality_check=lambda position: (
                can_place_branch_wire(
                    grid,
                    position,
                    routed_net.net_id,
                    junction
                )
            )
        )

        if path is None:
            continue

        # Reject paths that introduce
        # unintended contact with the junction.
        if any(
            position in horizontal_neighbors(junction)
            for position in path[2:]
        ):
            continue

        try:

            repeaters = plan_repeaters(
                path,
                initial_strength=wire.signal_strength,
                forbidden={0}
            )

        except ValueError:

            continue

        # Prefer shorter routes and fewer repeaters.
        cost = (
            len(path) - 1
            + 3 * len(repeaters)
        )

        if cost < best_cost:

            best_cost = cost

            best = (
                path,
                repeaters,
                wire.signal_strength
            )

    return best

def register_path(
    routed_net: RoutedNet,
    path: list[Position],
    repeaters: set[int],
    initial_strength: int = 15,
    reuse_junction: bool = False
):

    strengths = calculate_signal_strengths(
        path,
        repeaters,
        initial_strength
    )

    start_index = 1 if reuse_junction else 0

    for index in range(start_index, len(path)):

        position = path[index]

        routed_net.wires[position] = RoutedWire(
            position=position,
            net_id=routed_net.net_id,
            signal_strength=strengths[position],
            is_repeater=index in repeaters
        )

    routed_net.paths.append(path.copy())

def route_net(
    layout: PhysicalLayout,
    grid: RoutingGrid,
    net: RoutingNet
) -> RoutedNet:

    routed = RoutedNet(
        net_id=net.net_id
    )

    if not net.sinks:
        return routed

    # Route nearest destinations first.
    sinks = sorted(
        net.sinks,
        key=lambda sink: manhattan_distance(
            net.source.access,
            sink.access
        )
    )

    # -------------------------
    # Route first destination.
    # -------------------------

    first_sink = sinks[0]

    path = find_path(
        grid,
        net.source.access,
        first_sink.access,
        net.net_id
    )

    if path is None:
        raise RuntimeError(
            f"No initial route for net {net.net_id}"
        )

    repeaters = plan_repeaters(path)

    materialize_route(
        layout,
        grid,
        path,
        net.net_id,
        repeater_indices=repeaters
    )

    register_path(
        routed,
        path,
        repeaters
    )

    routed.connected_sinks.append(first_sink)

    # -------------------------
    # Route remaining branches.
    # -------------------------

    for sink in sinks[1:]:

        # A previous route may already have
        # passed through this access point.
        if sink.access in routed.wires:

            routed.connected_sinks.append(sink)
            continue

        result = find_branch_path(
            grid,
            routed,
            sink.access
        )

        if result is None:
            raise RuntimeError(
                f"No branch for net {net.net_id} "
                f"to {sink.owner}.{sink.pin}"
            )

        path, repeaters, strength = result

        materialize_route(
            layout,
            grid,
            path,
            net.net_id,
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

    # Update the entire electrical network.
    update_net_connections(
        layout,
        net,
        routed
    )

    return routed