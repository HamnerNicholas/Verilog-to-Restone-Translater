from dataclasses import dataclass
from collections import deque

from mapping.mapped_netlist import MappedNetlist


@dataclass
class DependencyGraph:

    predecessors: dict[str, set[str]]
    successors: dict[str, set[str]]

def build_dependency_graph(
    mapped: MappedNetlist
) -> DependencyGraph:

    predecessors = {
        name: set()
        for name in mapped.cells
    }

    successors = {
        name: set()
        for name in mapped.cells
    }

    for net in mapped.logical_netlist.nets.values():

        for driver in net.drivers:

            if driver.is_external:
                continue

            source = driver.owner

            for sink in net.sinks:

                if sink.is_external:
                    continue

                destination = sink.owner

                # Sequential cells terminate
                # combinational dependency paths.
                destination_cell = (
                    mapped.cells[destination]
                    .physical_cell
                )

                if destination_cell.is_sequential:
                    continue

                predecessors[destination].add(
                    source
                )

                successors[source].add(
                    destination
                )

    return DependencyGraph(
        predecessors=predecessors,
        successors=successors
    )

def topological_sort(
    graph: DependencyGraph
) -> list[str]:

    in_degree = {
        name: len(dependencies)
        for name, dependencies
        in graph.predecessors.items()
    }

    ready = deque(
        sorted(
            name
            for name, degree in in_degree.items()
            if degree == 0
        )
    )

    order = []

    while ready:

        current = ready.popleft()

        order.append(current)

        for successor in sorted(
            graph.successors[current]
        ):

            in_degree[successor] -= 1

            if in_degree[successor] == 0:
                ready.append(successor)

    if len(order) != len(in_degree):

        unresolved = [
            name
            for name, degree in in_degree.items()
            if degree > 0
        ]

        raise ValueError(
            "Combinational dependency cycle detected. "
            f"Unresolved cells: {unresolved}"
        )

    return order

def assign_stages(
    graph: DependencyGraph
) -> dict[str, int]:

    order = topological_sort(graph)

    stages = {}

    for name in order:

        dependencies = graph.predecessors[name]

        if not dependencies:

            stages[name] = 1

        else:

            stages[name] = 1 + max(
                stages[dependency]
                for dependency in dependencies
            )

    return stages

def group_by_stage(
    stages: dict[str, int]
) -> dict[int, list[str]]:

    groups = {}

    for name, stage in stages.items():

        groups.setdefault(
            stage, []
        ).append(name)

    return dict(sorted(groups.items()))