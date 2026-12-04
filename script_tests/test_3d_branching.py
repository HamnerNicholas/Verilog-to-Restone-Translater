from routing.routing_grid import RoutingGrid

from routing.routed_netlist import (
    RoutedNet,
    RoutedWire
)

from routing.three_d.router import (
    find_branch_path_3d
)

from routing.three_d.settings import (
    Routing3DSettings
)

from routing.three_d.geometry import (
    support_position,
    headroom_position,
    is_valid_transition
)

from routing.signal import (
    calculate_signal_strengths
)

from routing.three_d.rules import (
    can_place_branch_wire_3d,
    can_route_branch_transition
)

from routing.three_d.geometry import neighbors_3d

def main():

    settings = Routing3DSettings(height=9)

    grid = RoutingGrid(
        dimensions=(21, 9, 21)
    )

    net_id = 2

    routed_net = RoutedNet(
        net_id=net_id
    )

    # Simulate an existing elevated route.
    for index, x in enumerate(
        range(15, 4, -1)
    ):

        position = (x, 4, 5)

        support = support_position(position)

        grid.routed[position] = net_id

        grid.occupied.add(support)

        grid.route_supports[support] = net_id

        grid.reserved_air.add(
            headroom_position(position)
        )

        routed_net.wires[position] = RoutedWire(
            position=position,
            net_id=net_id,
            signal_strength=15 - index
        )

    goal = (8, 1, 12)

    grid.pin_access[goal] = net_id

    junction = (8, 4, 5)

    print("\nJUNCTION EXIT VALIDATION")

    for neighbor in neighbors_3d(junction):

        legal_position = can_place_branch_wire_3d(
            grid,
            neighbor,
            net_id,
            junction,
            settings
        )

        legal_transition = can_route_branch_transition(
            grid,
            junction,
            neighbor,
            net_id,
            junction,
            settings
        )

        print(
            f"{neighbor}: "
            f"position={legal_position}, "
            f"transition={legal_transition}"
        )

        expected_path = [
        (8, 4, 5),
        (8, 4, 6),
        (8, 4, 7),
        (8, 4, 8),
        (8, 4, 9),
        (8, 3, 10),
        (8, 2, 11),
        (8, 1, 12)
    ]

    print("\nMANUAL PATH VALIDATION")

    for a, b in zip(
        expected_path,
        expected_path[1:]
    ):

        legal = can_route_branch_transition(
            grid,
            a,
            b,
            net_id,
            expected_path[0],
            settings
        )

        print(f"{a} -> {b}: {legal}")

    result = find_branch_path_3d(
        grid,
        routed_net,
        goal,
        settings
    )

    if result is None:
        raise RuntimeError("No 3D branch found.")

    path, repeaters, strength = result

    strengths = calculate_signal_strengths(
        path,
        repeaters,
        strength
    )

    print("3D BRANCH ROUTING TEST")

    print(f"Junction: {path[0]}")
    print(f"Initial strength: {strength}")
    print(f"Destination: {goal}")

    print("\nBRANCH PATH")

    for index, position in enumerate(path):

        component = (
            "Repeater"
            if index in repeaters
            else "Dust"
        )

        print(
            f"{position}: "
            f"{component}, "
            f"strength={strengths[position]}"
        )

    vertical_moves = sum(
        a[1] != b[1]
        for a, b in zip(path, path[1:])
    )

    print("\nBRANCH SUMMARY")

    print(f"New positions: {len(path) - 1}")
    print(f"Vertical moves: {vertical_moves}")
    print(f"Repeaters: {len(repeaters)}")
    print(f"Final strength: {strengths[goal]}")

    assert path[0] in routed_net.wires
    assert path[-1] == goal

    assert vertical_moves >= 3

    assert strengths[goal] > 0

    assert not any(
        position in grid.routed
        for position in path[1:]
    )

    for a, b in zip(path, path[1:]):

        assert is_valid_transition(a, b)

    print("\n3D branch validation passed.")


if __name__ == "__main__":
    main()