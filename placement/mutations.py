from copy import deepcopy
from dataclasses import dataclass

from cells.cell import Position

from .placed_netlist import PlacedNetlist
from .placer import validate_placement


@dataclass(frozen=True)
class CellTranslation:

    cell_name: str
    offset: Position


def translate_cell(
    placed: PlacedNetlist,
    mutation: CellTranslation
) -> PlacedNetlist | None:

    candidate = deepcopy(placed)

    instance = candidate.mapped_netlist.cells[
        mutation.cell_name
    ]

    if instance.origin is None:
        raise ValueError("Cell is not placed.")

    ox, oy, oz = instance.origin
    dx, dy, dz = mutation.offset

    # Initially restrict placement to 2D.
    if dy != 0:
        raise ValueError(
            "Vertical placement not yet supported."
        )

    instance.origin = (
        ox + dx,
        oy + dy,
        oz + dz
    )

    errors = validate_placement(candidate)

    if errors:
        return None

    return candidate

def generate_translation_mutations(
    placed: PlacedNetlist,
    step: int = 1
):

    if step < 1:
        raise ValueError("Step must be positive.")

    offsets = (
        (step, 0, 0),
        (-step, 0, 0),
        (0, 0, step),
        (0, 0, -step)
    )

    for name in sorted(placed.mapped_netlist.cells):

        for offset in offsets:

            yield CellTranslation(
                cell_name=name,
                offset=offset
            )