from physical.layout import PhysicalLayout

from .settings import Routing3DSettings


def expand_routing_volume(
    layout: PhysicalLayout,
    settings: Routing3DSettings
):

    width, height, depth = layout.dimensions

    if settings.height < height:

        raise ValueError(
            "Routing height is smaller than "
            "existing physical layout."
        )

    if settings.outer_margin < 0:

        raise ValueError(
            "Outer routing margin cannot be negative."
        )

    layout.dimensions = (
        width + settings.outer_margin,
        settings.height,
        depth
    )

    print("\nROUTING VOLUME EXPANSION")

    print(
        f"Original dimensions: "
        f"{(width, height, depth)}"
    )

    print(
        f"Outer margin: "
        f"{settings.outer_margin}"
    )

    print(
        f"Expanded dimensions: "
        f"{layout.dimensions}"
    )