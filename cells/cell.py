from dataclasses import dataclass, field


Position = tuple[int, int, int]


@dataclass
class Block:
    position: Position
    block_type: str
    properties: dict[str, str] = field(
        default_factory=dict
    )

    nbt: dict | None = None


@dataclass
class CellPin:
    name: str
    direction: str
    position: Position
    facing: str


@dataclass
class CellTiming:
    input_pin: str
    output_pin: str
    delay_ticks: int


@dataclass
class StandardCell:
    name: str
    cell_type: str
    dimensions: Position

    pins: dict[str, CellPin]
    blocks: list[Block]

    timing: list[CellTiming] = field(
        default_factory=list
    )

    keepout: list[Position] = field(
        default_factory=list
    )