from physical.layout import PhysicalLayout

from routing.routing_grid import RoutingGrid

from routing.astar import find_path

from routing.three_d.astar import find_path_3d

from routing.three_d.settings import Routing3DSettings

from routing.three_d.materializer import (
    materialize_route_3d,
    update_wire_connections_3d
)

from physical.io_placer import (
    place_input,
    place_output
)

from export.structure_exporter import export_structure


def main():

    settings = Routing3DSettings(height=9)

    dimensions = (25, 9, 25)

    layout = PhysicalLayout(
        dimensions=dimensions
    )

    grid = RoutingGrid(
        dimensions=dimensions
    )

    # ---------------------------
    # Net A: westward connection.
    # ---------------------------

    source_a = place_input(
        layout,
        "a",
        0,
        2,
        22,
        12
    )

    sink_a = place_output(
        layout,
        "a_out",
        0,
        2,
        1,
        12
    )

    # ---------------------------
    # Net B: elevated connection.
    # ---------------------------

    source_b = place_input(
        layout,
        "b",
        0,
        3,
        15,
        3
    )

    sink_b = place_output(
        layout,
        "b_out",
        0,
        3,
        8,
        21
    )

    grid.occupied.update(
        layout.blocks.keys()
    )

    for endpoint in (
        source_a,
        sink_a,
        source_b,
        sink_b
    ):

        grid.pin_access[endpoint.access] = (
            endpoint.net_id
        )

    # Route the lower net.
    path_a = find_path_3d(
        grid,
        source_a.access,
        sink_a.access,
        2,
        settings,
        allow_vertical=False
    )

    if path_a is None:
        raise RuntimeError(
            "Failed to route lower net."
        )

    repeaters_a = materialize_route_3d(
        layout,
        grid,
        path_a,
        2,
        settings
    )

    update_wire_connections_3d(
        layout,
        path_a,
        source_a.position,
        sink_a.position
    )

    # Route the second net.
    path_b = find_path_3d(
        grid,
        source_b.access,
        sink_b.access,
        3,
        settings
    )

    if path_b is None:
        raise RuntimeError(
            "Failed to route second net."
        )

    repeaters_b = materialize_route_3d(
        layout,
        grid,
        path_b,
        3,
        settings
    )

    update_wire_connections_3d(
        layout,
        path_b,
        source_b.position,
        sink_b.position
    )

    print("3D MATERIALIZATION TEST")

    for name, path, repeaters in (
        ("A", path_a, repeaters_a),
        ("B", path_b, repeaters_b)
    ):

        print(f"\nNet {name}")

        print(f"Positions: {len(path)}")
        print(f"Repeaters: {repeaters}")

        print(
            f"Maximum elevation: "
            f"{max(p[1] for p in path)}"
        )

        for position in path:
            print(f"  {position}")

    print("\nPHYSICAL SUMMARY")

    print(f"Dimensions: {layout.dimensions}")
    print(f"Blocks: {len(layout.blocks)}")
    print(f"Routing positions: {len(grid.routed)}")
    print(f"Foundations: {len(grid.route_supports)}")
    print(f"Reserved air: {len(grid.reserved_air)}")

    export_structure(
        layout=layout,
        filename="build/test_3d_crossing.nbt",
        reference_structure=(
            "cells/structures/java_26_3/not_01.nbt"
        )
    )


if __name__ == "__main__":
    main()