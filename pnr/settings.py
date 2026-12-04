from dataclasses import dataclass, field

from placement.placer import PlacementSettings


@dataclass
class PnRSettings:

    placement: PlacementSettings = field(
        default_factory=lambda: PlacementSettings(
            channel_width=6,
            cell_spacing=5,
            margin=6
        )
    )

    routing_strategies: tuple[str, ...] = (
        "longest_first",
        "shortest_first",
        "fanout_first"
    )

    max_candidates: int = 100

    stop_on_success: bool = False

    optimize_io: bool = False

    max_io_candidates: int = 100