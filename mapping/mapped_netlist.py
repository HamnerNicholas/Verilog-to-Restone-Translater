from dataclasses import dataclass

from synthesis.netlist import Cell, Netlist
from cells.cell import StandardCell, Position


@dataclass
class MappedCell:

    logical_cell: Cell
    physical_cell: StandardCell

    origin: Position | None = None

    @property
    def name(self) -> str:
        return self.logical_cell.name


@dataclass
class MappedNetlist:

    logical_netlist: Netlist
    cells: dict[str, MappedCell]