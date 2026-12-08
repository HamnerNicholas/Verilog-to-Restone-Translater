from dataclasses import dataclass, field

from placement.placer import PlacementSettings

from routing.three_d.settings import Routing3DSettings

from placement.connectivity.settings import (
    ConnectivityPlacementSettings
)

@dataclass
class CompilerSettings:

    library_path: str = (
        "cells/definitions/java_26_3"
    )

    reference_structure: str = (
        "cells/structures/java_26_3/not_01.nbt"
    )

    placement: PlacementSettings = field(
        default_factory=lambda: PlacementSettings(
            channel_width=6,
            cell_spacing=5,
            margin=6
        )
    )

    routing: Routing3DSettings = field(
        default_factory=lambda: Routing3DSettings(
            height=9,
            horizontal_cost=1,
            vertical_cost=3,
            vertical_clearance=3
        )
    )

    rrouting_mode: str = "3d"

    routing_strategy: str = "shortest_first"

    input_clearance: int = 8

    io_spacing: int = 5

    escape_length: int = 4

    iterative: bool = False

    max_attempts: int = 20

    allow_partial: bool = False

    placement_mode: str = "stage"

    adaptive_io: bool = False

    connectivity: ConnectivityPlacementSettings = field(
        default_factory=ConnectivityPlacementSettings
    )

    # Placement caching.
    cache_placement: bool = False

    rebuild_placement: bool = False