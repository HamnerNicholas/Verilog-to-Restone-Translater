from functools import lru_cache

from cells.cell import Position
from synthesis.netlist import BitID

from routing.routing_grid import RoutingGrid

from .settings import Routing3DSettings

from .geometry import (
    HORIZONTAL_OFFSETS,
    support_position,
    headroom_position,
    is_valid_transition
)


# Precompute relative electrical neighbor offsets.
ELECTRICAL_OFFSETS = tuple(
    (dx, dy, dz)
    for dx, _, dz in HORIZONTAL_OFFSETS
    for dy in (-1, 0, 1)
)


def is_blocked(
    grid: RoutingGrid,
    position: Position
) -> bool:

    return (
        not grid.in_bounds(position)
        or position in grid.occupied
        or position in grid.reserved
        or position in grid.keepout
        or position in grid.routed
        or position in grid.route_supports
    )


@lru_cache(maxsize=65_536)
def electrical_neighbors(
    position: Position
) -> tuple[Position, ...]:

    x, y, z = position

    return tuple(
        (x + dx, y + dy, z + dz)
        for dx, dy, dz in ELECTRICAL_OFFSETS
    )


def can_place_wire_3d(
    grid: RoutingGrid,
    position: Position,
    net_id: BitID,
    settings: Routing3DSettings,
    junction: Position | None = None
) -> bool:

    x, y, z = position

    if y < settings.min_wire_y:
        return False

    if not grid.is_available(position, net_id):
        return False

    if position in grid.routed:
        return False

    support = support_position(position)
    headroom = headroom_position(position)

    # Cache frequently accessed grid collections.
    escape_channels = grid.escape_channels
    routed = grid.routed
    pin_access = grid.pin_access
    occupied = grid.occupied
    reserved = grid.reserved
    route_supports = grid.route_supports

    # Protect other nets' escape channels.
    for p in (position, support, headroom):

        if escape_channels.get(p, net_id) != net_id:
            return False

    # Foundation legality.
    if is_blocked(grid, support):
        return False

    if support in grid.reserved_air:
        return False

    if support in pin_access:
        return False

    # Headroom legality.
    if is_blocked(grid, headroom):
        return False

    if headroom in pin_access:
        return False

    # Precompute terminal and junction information.
    is_terminal = (
        pin_access.get(position) == net_id
    )

    junction_support = None

    if (
        junction is not None
        and routed.get(junction) == net_id
    ):

        junction_support = support_position(
            junction
        )

    # Electrical neighborhood.
    for neighbor in electrical_neighbors(position):

        if escape_channels.get(
            neighbor, net_id
        ) != net_id:
            return False

        if routed.get(
            neighbor, net_id
        ) != net_id:
            return False

        if pin_access.get(
            neighbor, net_id
        ) != net_id:
            return False

        # Reserved empty space is not a
        # physical electrical obstruction.
        if neighbor in occupied:

            intended_terminal = (
                is_terminal
                and neighbor[1] in (y, y - 1)
            )

            intended_junction_support = (
                neighbor == junction_support
                and route_supports.get(neighbor) == net_id
                and neighbor not in reserved
            )

            if not (
                intended_terminal
                or intended_junction_support
            ):
                return False
            
    # Vertical electrical separation.
    for dy in range(
        1,
        settings.vertical_clearance
    ):

        for sign in (-1, 1):

            neighbor = (
                x,
                y + sign * dy,
                z
            )

            if escape_channels.get(
                neighbor, net_id
            ) != net_id:
                return False

            if routed.get(
                neighbor, net_id
            ) != net_id:
                return False

        return True


def can_route_transition(
    grid: RoutingGrid,
    current: Position,
    following: Position,
    net_id: BitID,
    settings: Routing3DSettings,
    position_validated: bool = False
) -> bool:

    if not is_valid_transition(
        current,
        following
    ):
        return False

    # Skip redundant destination validation
    # only when the caller has already done it.
    if not position_validated:

        if not can_place_wire_3d(
            grid,
            following,
            net_id,
            settings
        ):
            return False

    # Horizontal transitions need no
    # additional staircase geometry.
    if current[1] == following[1]:
        return True

    lower = (
        current
        if current[1] < following[1]
        else following
    )

    clearance = headroom_position(lower)

    if is_blocked(grid, clearance):
        return False

    return True


def can_place_branch_wire_3d(
    grid: RoutingGrid,
    position: Position,
    net_id: BitID,
    junction: Position,
    settings: Routing3DSettings
) -> bool:

    # Permit reuse of the designated junction.
    if position == junction:

        return (
            grid.routed.get(position) == net_id
        )

    # can_place_wire_3d already rejects
    # existing routed wire positions.
    if not can_place_wire_3d(
        grid,
        position,
        net_id,
        settings,
        junction=junction
    ):
        return False

    routed = grid.routed

    # Prevent unintended connections to
    # other portions of the routing tree.
    for neighbor in electrical_neighbors(position):

        if (
            neighbor != junction
            and neighbor in routed
        ):
            return False

    return True


def can_route_branch_transition(
    grid: RoutingGrid,
    current: Position,
    following: Position,
    net_id: BitID,
    junction: Position,
    settings: Routing3DSettings,
    position_validated: bool = False
) -> bool:

    if not is_valid_transition(
        current,
        following
    ):
        return False

    # Do not return to an existing junction.
    if following == junction:
        return False

    if not position_validated:

        if not can_place_branch_wire_3d(
            grid,
            following,
            net_id,
            junction,
            settings
        ):
            return False

    # Check staircase headroom.
    if current[1] != following[1]:

        lower = (
            current
            if current[1] < following[1]
            else following
        )

        clearance = headroom_position(lower)

        if is_blocked(grid, clearance):
            return False

    return True