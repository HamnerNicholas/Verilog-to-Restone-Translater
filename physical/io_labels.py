from nbtlib import (
    Compound,
    List,
    String,
    Byte
)

from cells.cell import Block

from routing.endpoints import RoutingEndpoint

from .layout import PhysicalLayout


def create_sign_nbt(
    label: str,
    direction: str
) -> dict:

    return {
        "id": String("minecraft:sign"),

        "components": Compound({}),

        "is_waxed": Byte(0),

        "front_text": Compound({
            "has_glowing_text": Byte(0),
            "color": String("black"),

            "messages": List[String]([
                String(direction),
                String(label),
                String(""),
                String("")
            ])
        }),

        "back_text": Compound({
            "has_glowing_text": Byte(0),
            "color": String("black"),

            "messages": List[String]([
                String(""),
                String(""),
                String(""),
                String("")
            ])
        })
    }


def create_label(
    layout: PhysicalLayout,
    label: str,
    direction: str,
    x: int,
    z: int,
    rotation: int
):

    # Sign foundation.
    layout.add_block(
        Block(
            position=(x, 0, z),
            block_type="minecraft:stone"
        )
    )

    # Standing sign.
    layout.add_block(
        Block(
            position=(x, 1, z),

            block_type="minecraft:oak_sign",

            properties={
                "rotation": str(rotation),
                "waterlogged": "false"
            },

            nbt=create_sign_nbt(
                label,
                direction
            )
        )
    )


def add_io_labels(
    layout: PhysicalLayout,
    endpoints: dict[
        tuple[str, int],
        RoutingEndpoint
    ]
) -> PhysicalLayout:

    width, height, depth = layout.dimensions

    # Leave an air gap between labels
    # and the original circuit.
    padding = 2

    labeled = PhysicalLayout(
        dimensions=(
            width + 2 * padding,
            max(height, 3),
            depth
        )
    )

    # Copy the original circuit into the
    # expanded export layout.
    for block in layout.blocks.values():

        x, y, z = block.position

        labeled.add_block(
            Block(
                position=(
                    x + padding,
                    y,
                    z
                ),

                block_type=block.block_type,

                properties=block.properties.copy(),

                nbt=block.nbt
            )
        )

    # Generate a label for every external
    # input and output terminal.
    for key, endpoint in endpoints.items():

        name, index = key

        label = f"{name}[{index}]"

        _, _, z = endpoint.position

        if endpoint.direction == "source":

            create_label(
                labeled,
                label=label,
                direction="INPUT",
                x=width + 2 * padding - 1,
                z=z,
                rotation=12
            )

        elif endpoint.direction == "sink":

            create_label(
                labeled,
                label=label,
                direction="OUTPUT",
                x=0,
                z=z,
                rotation=4
            )

        else:

            raise ValueError(
                f"Invalid endpoint direction: "
                f"{endpoint.direction}"
            )

    print("\nI/O LABEL GENERATION")

    print(f"Labels: {len(endpoints)}")
    print(f"Original dimensions: {layout.dimensions}")
    print(f"Labeled dimensions: {labeled.dimensions}")

    return labeled