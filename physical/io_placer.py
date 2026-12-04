from cells.cell import Block

from placement.placed_netlist import PlacedNetlist

from routing.endpoints import RoutingEndpoint

from .layout import PhysicalLayout


def place_io(
    placed: PlacedNetlist,
    layout: PhysicalLayout,
    spacing: int = 3,
    input_order=None,
    output_order=None,
    input_clearance: int = 0,
    input_positions=None,
    output_positions=None
) -> dict[tuple[str, int], RoutingEndpoint]:

    if spacing < 3:
        raise ValueError(
            "I/O spacing must be at least 3."
        )

    if input_clearance < 0:
        raise ValueError(
            "Input clearance cannot be negative."
        )

    netlist = (
        placed.mapped_netlist.logical_netlist
    )

    endpoints = {}

    width, height, depth = layout.dimensions

    # Expand the eastern routing boundary.
    width += input_clearance

    inputs = {}
    outputs = {}

    # Collect individual port bits.
    for port in netlist.ports.values():

        for index, net_id in enumerate(port.bits):

            key = (port.name, index)

            if port.direction == "input":

                inputs[key] = net_id

            elif port.direction == "output":

                outputs[key] = net_id

            else:

                raise ValueError(
                    f"Unsupported port: {port.name}"
                )

    # =========================================
    # DEFAULT OR CUSTOM TERMINAL ORDERING
    # =========================================

    if input_order is None:
        input_order = list(inputs)

    if output_order is None:
        output_order = list(outputs)

    validate_io_order(inputs, input_order)
    validate_io_order(outputs, output_order)

    # =========================================
    # DEFAULT OR CUSTOM TERMINAL COORDINATES
    # =========================================

    if input_positions is None:

        input_positions = {
            key: 2 + slot * spacing
            for slot, key in enumerate(input_order)
        }

    if output_positions is None:

        output_positions = {
            key: 2 + slot * spacing
            for slot, key in enumerate(output_order)
        }

    # Validate custom coordinates.
    validate_io_positions(
        inputs,
        input_positions,
        spacing
    )

    validate_io_positions(
        outputs,
        output_positions,
        spacing
    )

    # =========================================
    # EXPAND LAYOUT DIMENSIONS
    # =========================================

    all_positions = [
        *input_positions.values(),
        *output_positions.values()
    ]

    required_depth = (
        max(len(inputs), len(outputs))
        * spacing + 2
    )

    if all_positions:

        required_depth = max(
            required_depth,
            max(all_positions) + 3
        )

    depth = max(
        depth,
        required_depth
    )

    layout.dimensions = (
        width,
        max(height, 3),
        depth
    )

    # =========================================
    # PLACE INPUT TERMINALS
    # =========================================

    for key in input_order:

        name, index = key

        endpoints[key] = place_input(
            layout,
            name,
            index,
            inputs[key],
            width - 3,
            input_positions[key]
        )

    # =========================================
    # PLACE OUTPUT TERMINALS
    # =========================================

    for key in output_order:

        name, index = key

        endpoints[key] = place_output(
            layout,
            name,
            index,
            outputs[key],
            1,
            output_positions[key]
        )

    return endpoints

def place_input(
    layout,
    name,
    index,
    net_id,
    x,
    z
):

    blocks = [

        # Repeater foundation.
        Block(
            position=(x, 0, z),
            block_type="minecraft:stone"
        ),

        # Lever support.
        Block(
            position=(x + 1, 0, z),
            block_type="minecraft:stone"
        ),

        Block(
            position=(x + 1, 1, z),
            block_type="minecraft:stone"
        ),

        # Input repeater.
        Block(
            position=(x, 1, z),
            block_type="minecraft:repeater",
            properties={
                "facing": "east",
                "delay": "1",
                "locked": "false",
                "powered": "false"
            }
        ),

        # Lever attached to eastern block face.
        Block(
            position=(x + 2, 1, z),
            block_type="minecraft:lever",
            properties={
                "face": "wall",
                "facing": "east",
                "powered": "false"
            }
        )
    ]

    for block in blocks:
        layout.add_block(block)

    return RoutingEndpoint(
        owner=name,
        pin=name,
        bit_index=index,
        net_id=net_id,
        position=(x, 1, z),
        access=(x - 1, 1, z),
        direction="source",
        is_external=True
    )

def place_output(
    layout,
    name,
    index,
    net_id,
    x,
    z
):

    blocks = [

        # Repeater foundation.
        Block(
            position=(x, 0, z),
            block_type="minecraft:stone"
        ),

        # Lamp foundation.
        Block(
            position=(x - 1, 0, z),
            block_type="minecraft:stone"
        ),

        # Output repeater.
        Block(
            position=(x, 1, z),
            block_type="minecraft:repeater",
            properties={
                "facing": "east",
                "delay": "1",
                "locked": "false",
                "powered": "false"
            }
        ),

        # Output indicator.
        Block(
            position=(x - 1, 1, z),
            block_type="minecraft:redstone_lamp",
            properties={
                "lit": "false"
            }
        )
    ]

    for block in blocks:
        layout.add_block(block)

    return RoutingEndpoint(
        owner=name,
        pin=name,
        bit_index=index,
        net_id=net_id,
        position=(x, 1, z),
        access=(x + 1, 1, z),
        direction="sink",
        is_external=True
    )

def validate_io_order(original, candidate):

    if len(original) != len(candidate):

        raise ValueError(
            "Incorrect number of I/O terminals."
        )

    if set(original) != set(candidate):

        raise ValueError(
            "Invalid I/O terminal ordering."
        )

def validate_io_positions(
    original,
    positions,
    spacing
):

    if set(original) != set(positions):

        raise ValueError(
            "Incorrect I/O position membership."
        )

    for key, z in positions.items():

        if type(z) is not int:

            raise ValueError(
                f"Non-integer I/O position: {key}"
            )

        if z < 2:

            raise ValueError(
                f"I/O position outside margin: {key}"
            )

    ordered = sorted(
        positions.values()
    )

    for previous, following in zip(
        ordered,
        ordered[1:]
    ):

        if following - previous < spacing:

            raise ValueError(
                "Insufficient I/O terminal spacing."
            )