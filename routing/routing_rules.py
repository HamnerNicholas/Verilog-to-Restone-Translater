from cells.cell import Position
from synthesis.netlist import BitID

from .routing_grid import RoutingGrid


HORIZONTAL_OFFSETS = (
    (1, 0, 0),
    (-1, 0, 0),
    (0, 0, 1),
    (0, 0, -1)
)


def horizontal_neighbors(
    position: Position
) -> list[Position]:

    x, y, z = position

    return [
        (x + dx, y + dy, z + dz)
        for dx, dy, dz in HORIZONTAL_OFFSETS
    ]


def can_place_wire(
    grid: RoutingGrid,
    position: Position,
    net_id: BitID
) -> bool:

    # Initial router operates at Y = 1.
    if position[1] != 1:
        return False

    # Check geometric availability.
    if not grid.is_available(position, net_id):
        return False

    x, y, z = position

    support = (x, y - 1, z)

    # Ensure space for a supporting block.
    if not grid.in_bounds(support):
        return False

    if support in grid.reserved:
        return False

    if support in grid.keepout:
        return False

    # Initially require an empty foundation
    # position so we can place our own stone.
    if support in grid.occupied:
        if grid.routed.get(position) != net_id:
            return False

    # Check neighboring positions.
    for neighbor in horizontal_neighbors(position):

        # Prevent shorts between routed nets.
        if neighbor in grid.routed:

            if grid.routed[neighbor] != net_id:
                return False

        # Protect other nets' access points.
        if neighbor in grid.pin_access:

            if grid.pin_access[neighbor] != net_id:
                return False

        # Avoid contact with existing components.
        if (
            neighbor in grid.occupied
            or neighbor in grid.reserved
        ):

            # Permit contact with the intended
            # repeater at a legal access point.
            if grid.pin_access.get(position) != net_id:
                return False

    return True

def can_place_branch_wire(
    grid: RoutingGrid,
    position: Position,
    net_id: BitID,
    junction: Position
) -> bool:

    # The existing junction is the only
    # routed position we may directly reuse.
    if position == junction:

        return (
            grid.routed.get(position) == net_id
        )

    if position in grid.routed:
        return False

    if not can_place_wire(
        grid,
        position,
        net_id
    ):
        return False

    # Prevent unintended connections to
    # other portions of the existing tree.
    for neighbor in horizontal_neighbors(position):

        if neighbor in grid.routed:

            if neighbor != junction:
                return False

    return True