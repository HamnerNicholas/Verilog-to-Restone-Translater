from dataclasses import dataclass
from math import prod

from cells.cell import Position
from synthesis.netlist import BitID

from routing.endpoints import RoutingNet


@dataclass
class NetPlacementCost:

    net_id: BitID

    manhattan_length: int

    hpwl: int

    fanout: int


@dataclass
class PlacementCost:

    nets: dict[BitID, NetPlacementCost]

    dimensions: Position

    @property
    def total_manhattan(self) -> int:

        return sum(
            net.manhattan_length
            for net in self.nets.values()
        )

    @property
    def total_hpwl(self) -> int:

        return sum(
            net.hpwl
            for net in self.nets.values()
        )

    @property
    def max_net_length(self) -> int:

        return max(
            (
                net.manhattan_length
                for net in self.nets.values()
            ),
            default=0
        )

    @property
    def volume(self) -> int:

        return prod(self.dimensions)

    @property
    def area(self) -> int:

        return (
            self.dimensions[0]
            * self.dimensions[2]
        )

def manhattan_distance(
    a: Position,
    b: Position
) -> int:

    return sum(
        abs(a[i] - b[i])
        for i in range(3)
    )


def calculate_hpwl(
    positions: list[Position]
) -> int:

    if not positions:
        return 0

    return sum(
        max(p[i] for p in positions)
        - min(p[i] for p in positions)
        for i in range(3)
    )


def evaluate_net(
    net: RoutingNet
) -> NetPlacementCost:

    source = net.source.access

    destinations = [
        sink.access
        for sink in net.sinks
    ]

    length = sum(
        manhattan_distance(source, sink)
        for sink in destinations
    )

    hpwl = calculate_hpwl([
        source,
        *destinations
    ])

    return NetPlacementCost(
        net_id=net.net_id,
        manhattan_length=length,
        hpwl=hpwl,
        fanout=len(destinations)
    )


def evaluate_placement(
    routing_nets: dict[BitID, RoutingNet],
    dimensions: Position
) -> PlacementCost:

    costs = {
        net_id: evaluate_net(net)
        for net_id, net in routing_nets.items()
    }

    return PlacementCost(
        nets=costs,
        dimensions=dimensions
    )