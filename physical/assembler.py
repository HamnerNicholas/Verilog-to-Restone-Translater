from cells.cell import Block

from placement.placed_netlist import PlacedNetlist

from .layout import PhysicalLayout


def assemble_layout(
    placed: PlacedNetlist
) -> PhysicalLayout:

    layout = PhysicalLayout(
        dimensions=placed.dimensions
    )

    for name, instance in (
        placed.mapped_netlist.cells.items()
    ):

        if instance.origin is None:
            raise ValueError(
                f"Cell {name} has not been placed."
            )

        ox, oy, oz = instance.origin

        for block in instance.physical_cell.blocks:

            bx, by, bz = block.position

            position = (
                ox + bx,
                oy + by,
                oz + bz
            )

            physical_block = Block(
                position=position,
                block_type=block.block_type,
                properties=block.properties.copy()
            )

            layout.add_block(physical_block)

    return layout