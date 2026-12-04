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

    layout.dimensions = (
        width,
        settings.height,
        depth
    )