from physical.layout import PhysicalLayout

from routing.routing_grid import RoutingGrid
from routing.global_router import RoutingResult

from routing.signal import is_straight

from .settings import Routing3DSettings

from .geometry import (
    support_position,
    headroom_position,
    is_valid_transition
)

from .rules import electrical_neighbors

from .materializer import get_dust_connection

def validate_routing_3d(
    layout: PhysicalLayout,
    grid: RoutingGrid,
    result: RoutingResult,
    settings: Routing3DSettings | None = None
) -> list[str]:

    if settings is None:
        settings = Routing3DSettings()

    errors = []

    if layout.dimensions != grid.dimensions:

        errors.append(
            "Layout and grid dimensions differ."
        )

    for net_id, routed in result.routed_nets.items():

        for position, wire in routed.wires.items():

            block = layout.get_block(position)

            if block is None:

                errors.append(
                    f"Missing wire at {position}"
                )

                continue

            # Verify component type.
            expected_type = (
                "minecraft:repeater"
                if wire.is_repeater
                else "minecraft:redstone_wire"
            )

            if block.block_type != expected_type:

                errors.append(
                    f"Incorrect component at {position}"
                )

            # Verify routing ownership.
            if grid.routed.get(position) != net_id:

                errors.append(
                    f"Incorrect net ownership at {position}"
                )

            # Verify predicted signal strength.
            if not 1 <= wire.signal_strength <= 15:

                errors.append(
                    f"Invalid signal strength at {position}"
                )

            # Verify foundation.
            support = support_position(position)

            support_block = layout.get_block(support)

            if (
                support_block is None
                or support_block.block_type
                != "minecraft:stone"
            ):

                errors.append(
                    f"Missing foundation at {position}"
                )

            if grid.route_supports.get(support) != net_id:

                errors.append(
                    f"Incorrect foundation ownership "
                    f"at {support}"
                )

            # Verify headroom.
            clearance = headroom_position(position)

            if layout.is_occupied(clearance):

                errors.append(
                    f"Obstructed headroom at {clearance}"
                )

            if clearance not in grid.reserved_air:

                errors.append(
                    f"Missing headroom reservation "
                    f"at {clearance}"
                )

            # Verify electrical separation.
            for neighbor in electrical_neighbors(position):

                owner = grid.routed.get(neighbor)

                if owner is not None and owner != net_id:

                    errors.append(
                        f"Electrical clearance violation: "
                        f"{position} and {neighbor}"
                    )

            # Verify stacked-wire separation.
            x, y, z = position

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

                    owner = grid.routed.get(neighbor)

                    if owner is not None and owner != net_id:

                        errors.append(
                            f"Vertical clearance violation: "
                            f"{position} and {neighbor}"
                        )

        # Verify every committed path.
        for path in routed.paths:

            for a, b in zip(path, path[1:]):

                if not is_valid_transition(a, b):

                    errors.append(
                        f"Invalid transition: {a} -> {b}"
                    )

                    continue

                # Verify dust connection states.
                for current, following in ((a, b), (b, a)):

                    block = layout.get_block(current)

                    if block is None:
                        continue

                    if (
                        block.block_type
                        != "minecraft:redstone_wire"
                    ):
                        continue

                    direction, expected = (
                        get_dust_connection(
                            current,
                            following
                        )
                    )

                    actual = block.properties.get(direction)

                    if actual != expected:

                        errors.append(
                            f"Incorrect dust connection "
                            f"at {current}: "
                            f"{direction}={actual}, "
                            f"expected {expected}"
                        )

            # Verify repeater geometry.
            for index, position in enumerate(path):

                wire = routed.wires.get(position)

                if wire is None:

                    errors.append(
                        f"Unregistered wire at {position}"
                    )

                    continue

                if wire.is_repeater:

                    if not is_straight(path, index):

                        errors.append(
                            f"Illegal repeater geometry "
                            f"at {position}"
                        )

        # Verify connected destinations.
        for sink in routed.connected_sinks:

            wire = routed.wires.get(sink.access)

            if wire is None:

                errors.append(
                    f"Disconnected sink: "
                    f"{sink.owner}.{sink.pin}"
                )

            elif wire.signal_strength <= 0:

                errors.append(
                    f"Unpowered sink: "
                    f"{sink.owner}.{sink.pin}"
                )

    # Verify all reserved air remains empty.
    for position in grid.reserved_air:

        if layout.is_occupied(position):

            errors.append(
                f"Reserved air obstructed at {position}"
            )

    # Remove duplicate error messages.
    return list(dict.fromkeys(errors))