from dataclasses import dataclass, field

type BitID = int | str


@dataclass
class Port:
    name: str
    direction: str
    bits: list[BitID]


@dataclass
class Pin:
    owner: str
    port: str
    bit_index: int = 0
    is_external: bool = False


@dataclass
class Cell:
    name: str
    cell_type: str
    inputs: dict[str, list[BitID]]
    outputs: dict[str, list[BitID]]


@dataclass
class Net:
    net_id: BitID
    names: list[str] = field(default_factory=list)
    drivers: list[Pin] = field(default_factory=list)
    sinks: list[Pin] = field(default_factory=list)


@dataclass
class Netlist:
    name: str
    ports: dict[str, Port]
    cells: dict[str, Cell]
    nets: dict[BitID, Net]