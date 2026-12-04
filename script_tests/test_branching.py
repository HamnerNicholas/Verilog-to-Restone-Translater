from routing.routing_grid import RoutingGrid

from routing.routed_netlist import (
    RoutedNet,
    RoutedWire
)

from routing.router import find_branch_path


def main():

    grid = RoutingGrid(
        dimensions=(20, 3, 15)
    )

    net_id = 2

    routed_net = RoutedNet(
        net_id=net_id
    )

    # Simulate an existing straight route.
    for index, x in enumerate(
        range(15, 4, -1)
    ):

        position = (x, 1, 5)

        grid.routed[position] = net_id
        grid.occupied.add((x, 0, 5))

        routed_net.wires[position] = RoutedWire(
            position=position,
            net_id=net_id,
            signal_strength=15 - index
        )

    goal = (8, 1, 12)

    grid.pin_access[goal] = net_id

    result = find_branch_path(
        grid,
        routed_net,
        goal
    )

    if result is None:

        raise RuntimeError(
            "No branch route found."
        )

    path, repeaters, strength = result

    print("BRANCH ROUTING TEST")

    print(f"Junction: {path[0]}")
    print(f"Initial strength: {strength}")
    print(f"Destination: {goal}")
    print(f"New wire positions: {len(path) - 1}")
    print(f"Repeaters: {repeaters}")

    print("\nROUTING MAP\n")

    for z in range(grid.dimensions[2]):

        row = ""

        for x in range(grid.dimensions[0]):

            position = (x, 1, z)

            if position == path[0]:
                row += "J "

            elif position == goal:
                row += "G "

            elif position in grid.routed:
                row += "= "

            elif position in path:
                row += "* "

            else:
                row += ". "

        print(row)

    assert path[0] in routed_net.wires
    assert path[-1] == goal

    print("\nBranch validation passed.")


if __name__ == "__main__":
    main()