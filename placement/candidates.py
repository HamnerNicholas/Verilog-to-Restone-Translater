from itertools import permutations, product
from math import factorial, prod

from mapping.mapped_netlist import MappedNetlist

from .dependency_graph import (
    build_dependency_graph,
    assign_stages,
    group_by_stage
)


def get_stage_order(
    mapped: MappedNetlist
) -> dict[int, list[str]]:

    graph = build_dependency_graph(mapped)

    stages = assign_stages(graph)

    return group_by_stage(stages)


def count_candidates(
    groups: dict[int, list[str]]
) -> int:

    return prod(
        factorial(len(names))
        for names in groups.values()
    )


def generate_candidates(
    groups: dict[int, list[str]],
    max_candidates: int = 1000
):

    total = count_candidates(groups)

    if total > max_candidates:

        raise ValueError(
            f"Exhaustive placement requires "
            f"{total} candidates. "
            f"Limit is {max_candidates}."
        )

    stage_ids = sorted(groups)

    stage_permutations = [
        permutations(groups[stage])
        for stage in stage_ids
    ]

    for combination in product(
        *stage_permutations
    ):

        yield {
            stage: list(names)
            for stage, names in zip(
                stage_ids,
                combination
            )
        }