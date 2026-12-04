from .geometry import (
    support_position,
    headroom_position,
    neighbors_3d
)

from .rules import (
    can_place_wire_3d,
    can_route_transition,
    electrical_neighbors,
    is_blocked
)


def describe_position(grid, position):

    return {
        "in_bounds": grid.in_bounds(position),
        "occupied": position in grid.occupied,
        "reserved": position in grid.reserved,
        "keepout": position in grid.keepout,
        "routed": grid.routed.get(position),
        "pin_access": grid.pin_access.get(position),
        "route_support": grid.route_supports.get(position),
        "reserved_air": position in grid.reserved_air
    }


def diagnose_endpoint(
    grid,
    endpoint,
    net_id,
    settings
):

    position = endpoint.access

    support = support_position(position)
    headroom = headroom_position(position)

    legal = can_place_wire_3d(
        grid,
        position,
        net_id,
        settings
    )

    print(f"\nEndpoint: {endpoint.owner}.{endpoint.pin}")
    print(f"Net: {net_id}")
    print(f"Terminal: {endpoint.position}")
    print(f"Access: {position}")
    print(f"Legal: {legal}")

    print("\n  ACCESS")
    print(f"    {describe_position(grid, position)}")

    print("\n  FOUNDATION")
    print(f"    Position: {support}")
    print(f"    Blocked: {is_blocked(grid, support)}")
    print(f"    {describe_position(grid, support)}")

    print("\n  HEADROOM")
    print(f"    Position: {headroom}")
    print(f"    Blocked: {is_blocked(grid, headroom)}")
    print(f"    {describe_position(grid, headroom)}")

    print("\n  NEIGHBOR OBSTRUCTIONS")

    for neighbor in electrical_neighbors(position):

        if (
            neighbor in grid.occupied
            or neighbor in grid.reserved
            or neighbor in grid.keepout
            or neighbor in grid.routed
            or neighbor in grid.pin_access
        ):

            print(f"    {neighbor}:")
            print(f"      {describe_position(grid, neighbor)}")

    print("\n  LEGAL EXITS")

    exits = []

    for neighbor in neighbors_3d(position):

        if can_route_transition(
            grid,
            position,
            neighbor,
            net_id,
            settings
        ):

            exits.append(neighbor)

            print(f"    {neighbor}")

    print(f"  Total legal exits: {len(exits)}")

    return legal, exits