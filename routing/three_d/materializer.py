from cells.cell import Block, Position
from synthesis.netlist import BitID

from physical.layout import PhysicalLayout

from routing.routing_grid import RoutingGrid

from routing.signal import (
    plan_repeaters,
    repeater_facing,
    calculate_signal_strengths,
    is_straight
)

from .settings import Routing3DSettings

from .geometry import (
    support_position,
    headroom_position,
    is_valid_transition
)

from .rules import (
    can_place_wire_3d,
    can_route_transition,
    can_place_branch_wire_3d,
    can_route_branch_transition,
    electrical_neighbors
)


DIRECTIONS = {
    (1, 0): "east",
    (-1, 0): "west",
    (0, 1): "south",
    (0, -1): "north"
}


def get_dust_connection(
    position: Position,
    neighbor: Position
) -> tuple[str, str]:

    if not is_valid_transition(position, neighbor):
        raise ValueError(
            f"Invalid dust connection: "
            f"{position} -> {neighbor}"
        )

    dx = neighbor[0] - position[0]
    dy = neighbor[1] - position[1]
    dz = neighbor[2] - position[2]

    direction = DIRECTIONS[(dx, dz)]

    connection = "up" if dy > 0 else "side"

    return direction, connection

def validate_path_geometry(
    grid: RoutingGrid,
    path: list[Position],
    net_id: BitID,
    settings: Routing3DSettings,
    reuse_junction: bool = False
):

    if not path:
        raise ValueError("Empty routing path.")

    if len(set(path)) != len(path):
        raise ValueError(
            "Path contains repeated positions."
        )

    junction = path[0] if reuse_junction else None
    start_index = 1 if reuse_junction else 0

    new_positions = path[start_index:]

    wires = set(path)

    supports = {
        support_position(position)
        for position in new_positions
    }

    headroom = {
        headroom_position(position)
        for position in path
    }

    # Validate internal physical geometry.
    if wires & supports:
        raise ValueError(
            "Wire intersects its own foundation."
        )

    if wires & headroom:
        raise ValueError(
            "Wire intersects reserved headroom."
        )

    if supports & headroom:
        raise ValueError(
            "Foundation obstructs route headroom."
        )

    # Validate individual wire positions.
    for position in path:

        if reuse_junction:

            legal = can_place_branch_wire_3d(
                grid,
                position,
                net_id,
                junction,
                settings
            )

        else:

            legal = can_place_wire_3d(
                grid,
                position,
                net_id,
                settings
            )

        if not legal:

            raise ValueError(
                f"Illegal wire position: {position}"
            )

    # Validate all transitions.
    for current, following in zip(
        path,
        path[1:]
    ):

        if reuse_junction:

            legal = can_route_branch_transition(
                grid,
                current,
                following,
                net_id,
                junction,
                settings
            )

        else:

            legal = can_route_transition(
                grid,
                current,
                following,
                net_id,
                settings
            )

        if not legal:

            raise ValueError(
                f"Illegal transition: "
                f"{current} -> {following}"
            )

    # Detect unintended connections within
    # the newly proposed path.
    indices = {
        position: index
        for index, position in enumerate(path)
    }

    for index, position in enumerate(path):

        for neighbor in electrical_neighbors(position):

            if neighbor not in indices:
                continue

            if abs(indices[neighbor] - index) != 1:

                raise ValueError(
                    f"Unintended route connection: "
                    f"{position} -> {neighbor}"
                )

    return supports, headroom

def materialize_route_3d(
    layout: PhysicalLayout,
    grid: RoutingGrid,
    path: list[Position],
    net_id: BitID,
    settings: Routing3DSettings | None = None,
    initial_strength: int = 15,
    reuse_junction: bool = False,
    repeater_indices: set[int] | None = None
) -> int:

    if settings is None:
        settings = Routing3DSettings()

    if not path:
        raise ValueError("Empty routing path.")

    start_index = 1 if reuse_junction else 0

    # Verify that the reused junction is dust.
    if reuse_junction:

        junction = path[0]

        block = layout.get_block(junction)

        if (
            block is None
            or block.block_type != "minecraft:redstone_wire"
            or grid.routed.get(junction) != net_id
        ):

            raise ValueError("Invalid branch junction.")

    supports, headroom = validate_path_geometry(
        grid,
        path,
        net_id,
        settings,
        reuse_junction=reuse_junction
    )

    # Generate a repeater plan if necessary.
    if repeater_indices is None:

        repeater_indices = plan_repeaters(
            path,
            initial_strength=initial_strength,
            forbidden={0} if reuse_junction else set()
        )

    if reuse_junction and 0 in repeater_indices:

        raise ValueError(
            "Cannot replace branch junction."
        )

    for index in repeater_indices:

        if not is_straight(path, index):

            raise ValueError(
                f"Illegal repeater position: {index}"
            )

    calculate_signal_strengths(
        path,
        repeater_indices,
        initial_strength
    )

    new_blocks = []

    # Generate new foundations.
    for position in sorted(supports):

        new_blocks.append(
            Block(
                position=position,
                block_type="minecraft:stone"
            )
        )

    # Generate new electrical components.
    for index in range(start_index, len(path)):

        position = path[index]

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

    # Commit physical geometry.
    for block in new_blocks:

        layout.add_block(block)

    # Register new wires.
    for position in path[start_index:]:

        grid.routed[position] = net_id

    # Register foundations.
    for position in supports:

        grid.occupied.add(position)

        grid.route_supports[position] = net_id

    # Preserve headroom.
    grid.reserved_air.update(headroom)

    return len(repeater_indices)

def update_wire_connections_3d(
    layout: PhysicalLayout,
    path: list[Position],
    source: Position,
    sink: Position
):

    for index, position in enumerate(path):

        block = layout.get_block(position)

        if block.block_type != "minecraft:redstone_wire":
            continue

        for direction in DIRECTIONS.values():
            block.properties[direction] = "none"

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

            direction, connection = (
                get_dust_connection(
                    position,
                    neighbor
                )
            )

            block.properties[direction] = connection

def update_net_connections_3d(
    layout: PhysicalLayout,
    routing_net,
    routed_net
):

    connections = {
        position: set()
        for position in routed_net.wires
    }

    # Construct connectivity from committed paths.
    for path in routed_net.paths:

        for a, b in zip(path, path[1:]):

            connections[a].add(b)
            connections[b].add(a)

    # Connect the source terminal.
    source = routing_net.source

    if source.access in connections:

        connections[source.access].add(
            source.position
        )

    # Connect successfully routed sinks.
    for sink in routed_net.connected_sinks:

        if sink.access in connections:

            connections[sink.access].add(
                sink.position
            )

    # Update every dust block.
    for position, neighbors in connections.items():

        block = layout.get_block(position)

        if block is None:

            raise ValueError(
                f"Missing routing block: {position}"
            )

        if block.block_type != "minecraft:redstone_wire":
            continue

        # Reset previous directional properties.
        for direction in DIRECTIONS.values():

            block.properties[direction] = "none"

        for neighbor in neighbors:

            direction, connection = (
                get_dust_connection(
                    position,
                    neighbor
                )
            )

            existing = block.properties[direction]

            if (
                existing != "none"
                and existing != connection
            ):

                raise ValueError(
                    f"Conflicting dust connections "
                    f"at {position}"
                )

            block.properties[direction] = connection