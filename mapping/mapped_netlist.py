from dataclasses import dataclass

from synthesis.netlist import Cell, Netlist
from cells.cell import StandardCell, Position


@dataclass
class MappedCell:

    logical_cell: Cell

    physical_cell: StandardCell

    origin: Position | None = None

    rotation: int = 0

    original_cell: StandardCell | None = None

    def __post_init__(self):

        if self.original_cell is None:

            self.original_cell = self.physical_cell

    @property
    def name(self) -> str:

        return self.logical_cell.name

    def set_rotation(self, rotation: int):

        from cells.rotation import rotate_cell

        if self.original_cell is None:
            raise RuntimeError(
                "Original standard cell is missing."
            )

        self.physical_cell = rotate_cell(
            self.original_cell,
            rotation
        )

        self.rotation = rotation


@dataclass
class MappedNetlist:

    logical_netlist: Netlist
    cells: dict[str, MappedCell]