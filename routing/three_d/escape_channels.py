from cells.cell import Position

from routing.routing_grid import RoutingGrid

from .geometry import (
    support_position,
    headroom_position
)


def get_escape_direction(endpoint) -> Position:

    return tuple(
        endpoint.access[i] - endpoint.position[i]
        for i in range(3)
    )


def reserve_escape_channels(
    grid: RoutingGrid,
    routing_nets,
    length: int = 2
):

    if length < 1:
        raise ValueError(
            "Escape channel length must be positive."
        )

    reservations = {}

    for net_id, net in routing_nets.items():

        endpoints = [
            net.source,
            *net.sinks
        ]

        for endpoint in endpoints:

            dx, dy, dz = get_escape_direction(
                endpoint
            )

            if dy != 0 or abs(dx) + abs(dz) != 1:

                raise ValueError(
                    "Invalid terminal direction."
                )

            x, y, z = endpoint.access

            for step in range(length):

                position = (
                    x + dx * step,
                    y,
                    z + dz * step
                )

                # Reserve the complete physical
                # footprint of a potential wire.
                footprint = (
                    position,
                    support_position(position),
                    headroom_position(position)
                )

                for p in footprint:

                    if not grid.in_bounds(p):
                        raise ValueError(
                            f"Escape outside grid: {p}"
                        )

                    if (
                        p in grid.occupied
                        or p in grid.reserved
                        or p in grid.keepout
                    ):
                        raise ValueError(
                            f"Blocked escape channel: {p}"
                        )

                    owner = grid.pin_access.get(p)

                    if owner is not None and owner != net_id:
                        raise ValueError(
                            f"Terminal conflict at {p}"
                        )

                    owner = reservations.get(p)

                    if owner is not None and owner != net_id:
                        raise ValueError(
                            f"Escape channel conflict at {p}"
                        )

                    reservations[p] = net_id

    grid.escape_channels = reservations

    return len(reservations)