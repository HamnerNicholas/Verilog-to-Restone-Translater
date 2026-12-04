import json

from pathlib import Path

from .cell import (
    Block,
    CellPin,
    CellTiming,
    StandardCell,
    SequentialInfo
)


class CellLibrary:

    def __init__(self):

        self.cells: dict[str, StandardCell] = {}

        self.primitives: dict[
            str, list[StandardCell]
        ] = {}

    def load(self, directory: str | Path):

        directory = Path(directory)

        if not directory.is_dir():
            raise FileNotFoundError(directory)

        for filename in sorted(directory.glob("*.json")):

            if filename.name == "manifest.json":
                continue

            cell = self.load_cell(filename)

            self.register(cell)

        if not self.cells:
            raise RuntimeError("Cell library is empty.")

    def load_cell(
        self,
        filename: str | Path
    ) -> StandardCell:

        with open(filename, "r") as file:
            data = json.load(file)

        pins = {
            name: CellPin(
                name=name,
                direction=pin["direction"],
                position=tuple(pin["position"]),
                facing=pin["facing"]
            )
            for name, pin in data["pins"].items()
        }

        blocks = [
            Block(
                position=tuple(block["position"]),
                block_type=block["block_type"],
                properties=block.get("properties", {})
            )
            for block in data["blocks"]
        ]

        timing = [
            CellTiming(
                input_pin=arc["input_pin"],
                output_pin=arc["output_pin"],
                delay_ticks=arc["delay_ticks"]
            )
            for arc in data.get("timing", [])
        ]

        sequential_data = data.get("sequential")

        sequential = None

        if sequential_data is not None:

            sequential = SequentialInfo(
                **sequential_data
            )

        return StandardCell(
            name=data["name"],
            cell_type=data["cell_type"],
            dimensions=tuple(data["dimensions"]),
            pins=pins,
            blocks=blocks,
            timing=timing,
            keepout=[
                tuple(position)
                for position in data.get("keepout", [])
            ],
            sequential=sequential
        )

    def register(self, cell: StandardCell):

        if cell.name in self.cells:
            raise ValueError(
                f"Duplicate cell name: {cell.name}"
            )

        self.cells[cell.name] = cell

        self.primitives.setdefault(
            cell.cell_type, []
        ).append(cell)

    def get_cell(self, name: str) -> StandardCell:

        return self.cells[name]

    def get_variants(
        self,
        cell_type: str
    ) -> list[StandardCell]:

        return list(
            self.primitives.get(cell_type, [])
        )

    def supports(self, cell_type: str) -> bool:

        return cell_type in self.primitives