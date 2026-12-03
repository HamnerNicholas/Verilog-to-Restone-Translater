import json

from .netlist import (
    Port,
    Pin,
    Cell,
    Net,
    Netlist
)


def parse_netlist(filename, top_module):

    with open(filename, "r") as file:
        data = json.load(file)

    if top_module not in data["modules"]:
        raise ValueError(
            f"Module {top_module} not found."
        )

    module = data["modules"][top_module]

    ports = {}
    cells = {}
    nets = {}

    def get_net(bit_id):

        if bit_id not in nets:
            nets[bit_id] = Net(net_id=bit_id)

        return nets[bit_id]

    # Parse signal names.
    for name, info in module["netnames"].items():

        for bit_id in info["bits"]:

            net = get_net(bit_id)

            if name not in net.names:
                net.names.append(name)

    # Parse external ports.
    for name, info in module["ports"].items():

        port = Port(
            name=name,
            direction=info["direction"],
            bits=info["bits"]
        )

        ports[name] = port

        for index, bit_id in enumerate(port.bits):

            net = get_net(bit_id)

            pin = Pin(
                owner=top_module,
                port=name,
                bit_index=index,
                is_external=True
            )

            if port.direction == "input":
                net.drivers.append(pin)

            elif port.direction == "output":
                net.sinks.append(pin)

            else:
                raise ValueError(
                    f"Unsupported direction: "
                    f"{port.direction}"
                )

    # Parse logic cells.
    for name, info in module["cells"].items():

        inputs = {}
        outputs = {}

        for port_name, bits in info["connections"].items():

            direction = info["port_directions"][port_name]

            if direction == "input":
                inputs[port_name] = bits

            elif direction == "output":
                outputs[port_name] = bits

            else:
                raise ValueError(
                    f"Unsupported direction: {direction}"
                )

            for index, bit_id in enumerate(bits):

                net = get_net(bit_id)

                pin = Pin(
                    owner=name,
                    port=port_name,
                    bit_index=index
                )

                if direction == "input":
                    net.sinks.append(pin)

                elif direction == "output":
                    net.drivers.append(pin)

        cells[name] = Cell(
            name=name,
            cell_type=info["type"],
            inputs=inputs,
            outputs=outputs
        )

    return Netlist(
        name=top_module,
        ports=ports,
        cells=cells,
        nets=nets
    )

def validate_netlist(netlist):

    errors = []

    for net in netlist.nets.values():

        # Constant signals will be handled by
        # our standard cell library.
        if net.net_id in ("0", "1"):
            if net.drivers:
                errors.append(
                    f"Constant net {net.net_id} "
                    f"has an unexpected driver."
                )
            continue

        # Undefined and high-impedance signals
        # are not supported.
        if net.net_id in ("x", "z"):
            errors.append(
                f"Unsupported signal: {net.net_id}"
            )
            continue

        if net.sinks and not net.drivers:
            errors.append(
                f"Net {net.net_id} has no driver."
            )

        if len(net.drivers) > 1:
            errors.append(
                f"Net {net.net_id} has multiple drivers."
            )

    return errors