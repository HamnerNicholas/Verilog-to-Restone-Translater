from physical.layout import PhysicalLayout

from .routing_grid import RoutingGrid
from .global_router import RoutingResult
from .routing_rules import horizontal_neighbors


def validate_routing(
    layout: PhysicalLayout,
    grid: RoutingGrid,
    result: RoutingResult
) -> list[str]:

    errors = []

    for net_id, routed in result.routed_nets.items():

        for position, wire in routed.wires.items():

            block = layout.get_block(position)

            if block is None:

                errors.append(
                    f"Missing routing block at {position}"
                )

                continue

            if grid.routed.get(position) != net_id:

                errors.append(
                    f"Incorrect net ownership at {position}"
                )

            if not 1 <= wire.signal_strength <= 15:

                errors.append(
                    f"Invalid signal strength at {position}"
                )

            x, y, z = position

            support = layout.get_block(
                (x, y - 1, z)
            )

            if (
                support is None
                or support.block_type != "minecraft:stone"
            ):

                errors.append(
                    f"Missing support at {position}"
                )

            # Check separation from unrelated nets.
            for neighbor in horizontal_neighbors(position):

                if neighbor not in grid.routed:
                    continue

                if grid.routed[neighbor] != net_id:

                    errors.append(
                        f"Net clearance violation: "
                        f"{position} and {neighbor}"
                    )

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

    return errors