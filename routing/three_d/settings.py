from dataclasses import dataclass


@dataclass
class Routing3DSettings:

    height: int = 9

    min_wire_y: int = 1

    horizontal_cost: int = 1

    vertical_cost: int = 1

    vertical_clearance: int = 3

    preferred_layers: tuple[int, ...] = (
        1, 4, 7
    )

    max_search_expansions: int = 10_000

    max_branch_candidates: int = 8

    heuristic_weight: float = 1.75