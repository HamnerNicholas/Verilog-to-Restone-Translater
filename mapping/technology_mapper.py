from synthesis.netlist import Netlist, Cell

from cells.library import CellLibrary
from cells.cell import StandardCell

from .mapped_netlist import (
    MappedCell,
    MappedNetlist
)


def map_netlist(
    netlist: Netlist,
    library: CellLibrary
) -> MappedNetlist:

    mapped_cells = {}

    for name, logical_cell in netlist.cells.items():

        # Find compatible physical implementations.
        variants = library.get_variants(
            logical_cell.cell_type
        )

        if not variants:
            raise ValueError(
                f"Unsupported primitive: "
                f"{logical_cell.cell_type}"
            )

        # Select a physical implementation.
        physical_cell = variants[0]

        # Verify logical and physical compatibility.
        validate_interface(
            logical_cell,
            physical_cell
        )

        # Create a mapped instance.
        mapped_cells[name] = MappedCell(
            logical_cell=logical_cell,
            physical_cell=physical_cell
        )

    return MappedNetlist(
        logical_netlist=netlist,
        cells=mapped_cells
    )

def validate_interface(
    logical_cell: Cell,
    physical_cell: StandardCell
):

    logical_inputs = set(
        logical_cell.inputs
    )

    logical_outputs = set(
        logical_cell.outputs
    )

    physical_inputs = {
        name
        for name, pin in physical_cell.pins.items()
        if pin.direction == "input"
    }

    physical_outputs = {
        name
        for name, pin in physical_cell.pins.items()
        if pin.direction == "output"
    }

    # Verify input pin names.
    if logical_inputs != physical_inputs:
        raise ValueError(
            f"Input pin mismatch for "
            f"{logical_cell.name}: "
            f"{logical_inputs} != {physical_inputs}"
        )

    # Verify output pin names.
    if logical_outputs != physical_outputs:
        raise ValueError(
            f"Output pin mismatch for "
            f"{logical_cell.name}: "
            f"{logical_outputs} != {physical_outputs}"
        )

    # Verify single-bit input pins.
    for name, bits in logical_cell.inputs.items():

        if len(bits) != 1:
            raise ValueError(
                f"Unsupported multi-bit input: {name}"
            )

    # Verify single-bit output pins.
    for name, bits in logical_cell.outputs.items():

        if len(bits) != 1:
            raise ValueError(
                f"Unsupported multi-bit output: {name}"
            )