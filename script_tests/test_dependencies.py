from synthesis.netlist_parser import (
    parse_netlist,
    validate_netlist
)

from cells.library import CellLibrary

from mapping.technology_mapper import map_netlist

from placement.dependency_graph import (
    build_dependency_graph,
    topological_sort,
    assign_stages,
    group_by_stage
)


def main():

    netlist = parse_netlist(
        "build/netlist.json",
        "full_adder"
    )

    errors = validate_netlist(netlist)

    if errors:
        raise ValueError("\n".join(errors))

    library = CellLibrary()

    library.load(
        "cells/definitions/java_26_3"
    )

    mapped = map_netlist(
        netlist,
        library
    )

    graph = build_dependency_graph(mapped)

    print("DEPENDENCY GRAPH")

    for name in mapped.cells:

        print(f"\n{name}")

        print("  Predecessors:")

        for predecessor in sorted(
            graph.predecessors[name]
        ):
            print(f"    {predecessor}")

        print("  Successors:")

        for successor in sorted(
            graph.successors[name]
        ):
            print(f"    {successor}")

    print("\nTOPOLOGICAL ORDER")

    order = topological_sort(graph)

    for index, name in enumerate(order):

        physical = mapped.cells[name].physical_cell

        print(
            f"  {index + 1}. "
            f"{name} ({physical.name})"
        )

    stages = assign_stages(graph)

    groups = group_by_stage(stages)

    print("\nLOGIC STAGES")

    for stage, names in groups.items():

        print(f"\nStage {stage}:")

        for name in names:

            physical = mapped.cells[name].physical_cell

            print(
                f"  {name} "
                f"({physical.name})"
            )

    print(f"\nTotal stages: {len(groups)}")


if __name__ == "__main__":
    main()