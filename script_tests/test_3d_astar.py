from routing.routing_grid import RoutingGrid

from routing.astar import find_path

from routing.three_d.astar import (
    find_path_3d,
    movement_cost
)

from routing.three_d.settings import (
    Routing3DSettings
)

from routing.three_d.geometry import (
    is_valid_transition
)


def main():

    settings = Routing3DSettings(
        height=9
    )

    grid = RoutingGrid(
        dimensions=(21, settings.height, 21)
    )

    existing_net = 2
    new_net = 3

    # Create a continuous existing wire
    # across the entire X dimension.
    for x in range(grid.dimensions[0]):

        wire = (x, 1, 10)
        support = (x, 0, 10)

        grid.routed[wire] = existing_net

        grid.occupied.add(support)

        grid.route_supports[support] = (
            existing_net
        )

        grid.reserved_air.add(
            (x, 2, 10)
        )

    start = (10, 1, 3)
    goal = (10, 1, 17)

    grid.pin_access[start] = new_net
    grid.pin_access[goal] = new_net

    print("3D CROSSING TEST")
    print(f"Dimensions: {grid.dimensions}")
    print(f"Source: {start}")
    print(f"Destination: {goal}")

    # Confirm our original planar router fails.
    path_2d = find_path(
        grid,
        start,
        goal,
        new_net
    )

    print(f"\n2D route found: {path_2d is not None}")

    assert path_2d is None

    # Attempt the same connection in 3D.
    path = find_path_3d(
        grid,
        start,
        goal,
        new_net,
        settings
    )

    if path is None:
        raise RuntimeError("No 3D route found.")

    print("\n3D ROUTE")

    for position in path:
        print(position)

    vertical_moves = sum(
        a[1] != b[1]
        for a, b in zip(path, path[1:])
    )

    cost = sum(
        movement_cost(a, b, settings)
        for a, b in zip(path, path[1:])
    )

    print("\nROUTING SUMMARY")
    print(f"Wire positions: {len(path)}")
    print(f"Path length: {len(path) - 1}")
    print(f"Vertical moves: {vertical_moves}")
    print(f"Maximum elevation: {max(p[1] for p in path)}")
    print(f"Routing cost: {cost}")

    assert path[0] == start
    assert path[-1] == goal

    assert vertical_moves > 0

    for a, b in zip(path, path[1:]):

        assert is_valid_transition(a, b)

    assert not any(
        position in grid.routed
        for position in path
    )

    # Verify crossing elevation.
    crossings = [
        position
        for position in path
        if position[2] == 10
    ]

    assert crossings

    assert all(
        position[1] >= 4
        for position in crossings
    )

    print("\n3D path validation passed.")


if __name__ == "__main__":
    main()