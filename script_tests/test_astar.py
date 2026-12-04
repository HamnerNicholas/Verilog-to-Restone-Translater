from routing.routing_grid import RoutingGrid
from routing.astar import find_path


def main():

    grid = RoutingGrid(
        dimensions=(15, 3, 11)
    )

    # Create a rectangular obstacle.
    for x in range(5, 10):
        for z in range(3, 8):
            for y in range(2):

                grid.reserved.add(
                    (x, y, z)
                )

    start = (2, 1, 5)
    goal = (12, 1, 5)

    net_id = 2

    grid.pin_access[start] = net_id
    grid.pin_access[goal] = net_id

    path = find_path(
        grid,
        start,
        goal,
        net_id
    )

    if path is None:
        raise RuntimeError("No route found.")

    print("A* ROUTING TEST")
    print(f"Source: {start}")
    print(f"Destination: {goal}")
    print(f"Wire positions: {len(path)}")
    print(f"Path length: {len(path) - 1}")

    path_positions = set(path)

    print("\nROUTING MAP\n")

    for z in range(grid.dimensions[2]):

        row = ""

        for x in range(grid.dimensions[0]):

            position = (x, 1, z)

            if position == start:
                row += "S "

            elif position == goal:
                row += "G "

            elif position in grid.reserved:
                row += "# "

            elif position in path_positions:
                row += "* "

            else:
                row += ". "

        print(row)

    assert path[0] == start
    assert path[-1] == goal

    assert not any(
        position in grid.reserved
        for position in path
    )

    for a, b in zip(path, path[1:]):

        assert sum(
            abs(a[i] - b[i])
            for i in range(3)
        ) == 1

    print("\nPath validation passed.")


if __name__ == "__main__":
    main()