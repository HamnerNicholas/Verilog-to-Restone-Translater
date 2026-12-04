from cells.cell import Block, Position
from synthesis.netlist import BitID

from physical.layout import PhysicalLayout

from .routing_grid import RoutingGrid
from .routing_rules import (
    can_place_wire,
    can_place_branch_wire
)

from .signal import (
    plan_repeaters,
    repeater_facing,
    calculate_signal_strengths,
    is_straight
)

def materialize_route(
    layout: PhysicalLayout,
    grid: RoutingGrid,
    path: list[Position],
    net_id: BitID,
    initial_strength: int = 15,
    reuse_junction: bool = False,
    repeater_indices: set[int] | None = None
) -> int:

    if not path:
        raise ValueError("Empty routing path.")

    if len(set(path)) != len(path):
        raise ValueError("Path contains repeated positions.")

    junction = path[0] if reuse_junction else None
    start_index = 1 if reuse_junction else 0

    if reuse_junction:

        block = layout.get_block(junction)

        if (
            block is None
            or block.block_type != "minecraft:redstone_wire"
            or grid.routed.get(junction) != net_id
        ):
            raise ValueError("Invalid branch junction.")

    # Validate routing positions.
    for position in path[start_index:]:

        if reuse_junction:

            legal = can_place_branch_wire(
                grid,
                position,
                net_id,
                junction
            )

        else:

            legal = can_place_wire(
                grid,
                position,
                net_id
            )

        if not legal or position in grid.routed:
            raise ValueError(
                f"Illegal wire position: {position}"
            )

    # Validate path continuity.
    for previous, current in zip(path, path[1:]):

        distance = sum(
            abs(current[i] - previous[i])
            for i in range(3)
        )

        if distance != 1:
            raise ValueError("Non-contiguous path.")

    # Generate a repeater plan if none was supplied.
    if repeater_indices is None:

        repeater_indices = plan_repeaters(
            path,
            initial_strength=initial_strength,
            forbidden={0} if reuse_junction else set()
        )

    if reuse_junction and 0 in repeater_indices:
        raise ValueError("Cannot replace junction.")

    # Validate supplied repeater positions.
    for index in repeater_indices:

        if not is_straight(path, index):
            raise ValueError(
                f"Invalid repeater index: {index}"
            )

    calculate_signal_strengths(
        path,
        repeater_indices,
        initial_strength
    )

    new_blocks = []

    for index in range(start_index, len(path)):

        position = path[index]

        x, y, z = position

        support = (x, y - 1, z)

        new_blocks.append(
            Block(
                position=support,
                block_type="minecraft:stone"
            )
        )

        if index in repeater_indices:

            block = Block(
                position=position,
                block_type="minecraft:repeater",
                properties={
                    "facing": repeater_facing(
                        path[index - 1],
                        position
                    ),
                    "delay": "1",
                    "locked": "false",
                    "powered": "false"
                }
            )

        else:

            block = Block(
                position=position,
                block_type="minecraft:redstone_wire",
                properties={
                    "north": "none",
                    "south": "none",
                    "east": "none",
                    "west": "none",
                    "power": "0"
                }
            )

        new_blocks.append(block)

    # Validate before committing.
    for block in new_blocks:

        if not layout.in_bounds(block.position):
            raise ValueError(
                f"Block outside layout: {block.position}"
            )

        if layout.is_occupied(block.position):
            raise ValueError(
                f"Block collision: {block.position}"
            )

    # Commit physical blocks.
    for block in new_blocks:
        layout.add_block(block)

    # Update routing ownership.
    for position in path[start_index:]:

        grid.routed[position] = net_id

        x, y, z = position

        grid.occupied.add(
            (x, y - 1, z)
        )

    return len(repeater_indices)

def update_wire_connections(
    layout: PhysicalLayout,
    path: list[Position],
    source: Position,
    sink: Position
):

    directions = {
        (1, 0, 0): "east",
        (-1, 0, 0): "west",
        (0, 0, 1): "south",
        (0, 0, -1): "north"
    }

    for index, position in enumerate(path):

        block = layout.get_block(position)

        if block.block_type != "minecraft:redstone_wire":
            continue

        previous = (
            source
            if index == 0
            else path[index - 1]
        )

        following = (
            sink
            if index == len(path) - 1
            else path[index + 1]
        )

        for neighbor in (previous, following):

            offset = tuple(
                neighbor[i] - position[i]
                for i in range(3)
            )

            if offset not in directions:
                raise ValueError(
                    f"Invalid wire connection: {offset}"
                )

            direction = directions[offset]

            block.properties[direction] = "side"

def update_net_connections(
    layout: PhysicalLayout,
    routing_net,
    routed_net
):

    directions = {
        (1, 0, 0): "east",
        (-1, 0, 0): "west",
        (0, 0, 1): "south",
        (0, 0, -1): "north"
    }

    # All physical terminal repeaters.
    terminals = {
        routing_net.source.position,
        *(
            sink.position
            for sink in routing_net.sinks
        )
    }

    for position in routed_net.wires:

        block = layout.get_block(position)

        if block.block_type != "minecraft:redstone_wire":
            continue

        # Reset directional states.
        for direction in directions.values():
            block.properties[direction] = "none"

        x, y, z = position

        for offset, direction in directions.items():

            dx, dy, dz = offset

            neighbor = (
                x + dx,
                y + dy,
                z + dz
            )

            if (
                neighbor not in routed_net.wires
                and neighbor not in terminals
            ):
                continue

            neighbor_block = layout.get_block(neighbor)

            if neighbor_block is None:
                continue

            if (
                neighbor_block.block_type
                == "minecraft:repeater"
            ):

                facing = neighbor_block.properties["facing"]

                # Repeaters connect only along
                # their input/output axis.
                if direction in ("east", "west"):

                    if facing not in ("east", "west"):
                        continue

                else:

                    if facing not in ("north", "south"):
                        continue

            block.properties[direction] = "side"