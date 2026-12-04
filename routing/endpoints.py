from dataclasses import dataclass, field

from cells.cell import Position
from synthesis.netlist import BitID

from placement.placed_netlist import PlacedNetlist
from synthesis.netlist import Pin

@dataclass
class RoutingEndpoint:

    owner: str
    pin: str
    bit_index: int

    net_id: BitID

    position: Position
    access: Position

    direction: str

    is_external: bool = False


@dataclass
class RoutingNet:

    net_id: BitID

    names: list[str]

    source: RoutingEndpoint

    sinks: list[RoutingEndpoint] = field(
        default_factory=list
    )

def resolve_endpoint(
    placed: PlacedNetlist,
    pin: Pin,
    net_id: BitID,
    direction: str,
    external_endpoints
) -> RoutingEndpoint:

    if pin.is_external:

        endpoint = external_endpoints[
            (pin.port, pin.bit_index)
        ]

        if (
            endpoint.net_id != net_id
            or endpoint.direction != direction
        ):
            raise ValueError(
                f"External endpoint mismatch: {pin.port}"
            )

        return endpoint

    return RoutingEndpoint(
        owner=pin.owner,
        pin=pin.port,
        bit_index=pin.bit_index,
        net_id=net_id,

        position=placed.get_pin_position(
            pin.owner,
            pin.port
        ),

        access=placed.get_pin_access_position(
            pin.owner,
            pin.port
        ),

        direction=direction
    )

def build_routing_nets(
    placed: PlacedNetlist,
    external_endpoints
) -> dict[BitID, RoutingNet]:

    routing_nets = {}

    netlist = placed.mapped_netlist.logical_netlist

    for net_id, net in netlist.nets.items():

        # Ignore unused signals.
        if not net.sinks:
            continue

        # Constant sources will be implemented later.
        if net_id in ("0", "1"):
            raise ValueError(
                "Constant routing not yet supported."
            )

        if len(net.drivers) != 1:
            raise ValueError(
                f"Net {net_id} must have one driver."
            )

        source = resolve_endpoint(
            placed,
            net.drivers[0],
            net_id,
            "source",
            external_endpoints
        )

        sinks = [

            resolve_endpoint(
                placed,
                sink,
                net_id,
                "sink",
                external_endpoints
            )

            for sink in net.sinks
        ]

        routing_nets[net_id] = RoutingNet(
            net_id=net_id,
            names=net.names.copy(),
            source=source,
            sinks=sinks
        )

    return routing_nets