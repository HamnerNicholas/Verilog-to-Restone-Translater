from dataclasses import dataclass, field

from cells.cell import Block, Position


@dataclass
class PhysicalLayout:

    dimensions: Position

    blocks: dict[Position, Block] = field(
        default_factory=dict
    )

    def in_bounds(self, position: Position) -> bool:

        x, y, z = position
        dx, dy, dz = self.dimensions

        return (
            0 <= x < dx
            and 0 <= y < dy
            and 0 <= z < dz
        )

    def add_block(self, block: Block):

        position = block.position

        if not self.in_bounds(position):
            raise ValueError(
                f"Block outside layout: {position}"
            )

        if position in self.blocks:
            raise ValueError(
                f"Block collision at {position}"
            )

        self.blocks[position] = block

    def get_block(
        self,
        position: Position
    ) -> Block | None:

        return self.blocks.get(position)

    def is_occupied(
        self,
        position: Position
    ) -> bool:

        return position in self.blocks