from dataclasses import dataclass, field

from placement.placed_netlist import PlacedNetlist
from placement.cost import PlacementCost

from physical.layout import PhysicalLayout

from routing.routing_grid import RoutingGrid
from routing.global_router import RoutingResult


@dataclass
class PnRCandidate:

    candidate_id: int

    strategy: str

    placed: PlacedNetlist

    layout: PhysicalLayout

    grid: RoutingGrid

    placement_cost: PlacementCost

    routing_result: RoutingResult

    drc_errors: list[str]

    elapsed: float

    @property
    def success(self) -> bool:

        return (
            self.routing_result.success
            and not self.drc_errors
        )

    @property
    def score(self) -> tuple:

        return (
            bool(self.drc_errors),
            len(self.routing_result.failed_nets),
            self.routing_result.total_repeaters,
            self.routing_result.total_dust,
            self.placement_cost.volume
        )

    io_candidate_id: int = 0

    input_order: list[tuple[str, int]] = field(
        default_factory=list
    )

    output_order: list[tuple[str, int]] = field(
        default_factory=list
    )


@dataclass
class PnRResult:

    candidates: list[PnRCandidate] = field(
        default_factory=list
    )

    @property
    def best(self) -> PnRCandidate:

        if not self.candidates:
            raise RuntimeError(
                "No P&R candidates evaluated."
            )

        return min(
            self.candidates,
            key=lambda candidate: candidate.score
        )

    @property
    def success(self) -> bool:

        return (
            bool(self.candidates)
            and self.best.success
        )