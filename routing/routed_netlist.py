from dataclasses import dataclass, field

from cells.cell import Position
from synthesis.netlist import BitID

from .endpoints import RoutingEndpoint


@dataclass
class RoutedWire:

    position: Position
    net_id: BitID

    signal_strength: int

    is_repeater: bool = False


@dataclass
class RoutedNet:

    net_id: BitID

    wires: dict[Position, RoutedWire] = field(
        default_factory=dict
    )

    paths: list[list[Position]] = field(
        default_factory=list
    )

    connected_sinks: list[RoutingEndpoint] = field(
        default_factory=list
    )

    @property
    def repeater_count(self) -> int:

        return sum(
            wire.is_repeater
            for wire in self.wires.values()
        )

    @property
    def dust_count(self) -> int:

        return sum(
            not wire.is_repeater
            for wire in self.wires.values()
        )