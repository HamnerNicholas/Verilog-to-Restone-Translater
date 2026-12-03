from dataclasses import dataclass

from cells.cell import Position
from mapping.mapped_netlist import MappedNetlist


@dataclass
class PlacedNetlist:

    mapped_netlist: MappedNetlist

    stages: dict[str, int]

    dimensions: Position

    def get_pin_position(
        self,
        cell_name: str,
        pin_name: str
    ) -> Position:

        instance = self.mapped_netlist.cells[cell_name]

        if instance.origin is None:
            raise ValueError(
                f"Cell {cell_name} has not been placed."
            )

        pin = instance.physical_cell.pins[pin_name]

        ox, oy, oz = instance.origin
        px, py, pz = pin.position

        return (
            ox + px,
            oy + py,
            oz + pz
        )

    def get_pin_access_position(
        self,
        cell_name: str,
        pin_name: str
    ) -> Position:

        instance = self.mapped_netlist.cells[cell_name]

        pin = instance.physical_cell.pins[pin_name]

        x, y, z = self.get_pin_position(
            cell_name,
            pin_name
        )

        offsets = {
            "east":  (1, 0, 0),
            "west":  (-1, 0, 0),
            "north": (0, 0, -1),
            "south": (0, 0, 1),
            "up":    (0, 1, 0),
            "down":  (0, -1, 0)
        }

        dx, dy, dz = offsets[pin.facing]

        return (
            x + dx,
            y + dy,
            z + dz
        )