from physical.layout import PhysicalLayout

from routing.routing_grid import RoutingGrid

from routing.astar import find_path

from routing.three_d.astar import find_path_3d

from routing.three_d.settings import Routing3DSettings

from routing.endpoints import RoutingNet

from routing.three_d.router import route_net_3d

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

    dimensions = (29, 9, 25)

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

    sink_b2 = place_output(
        layout,
        "b_out_2",
        0,
        3,
        17,
        21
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
        sink_b,
        sink_b2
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

    net_b = RoutingNet(
        net_id=3,
        names=["b"],
        source=source_b,
        sinks=[sink_b, sink_b2]
    )

    routed_b = route_net_3d(
        layout,
        grid,
        net_b,
        settings
    )

    if path_b is None:
        raise RuntimeError(
            "Failed to route second net."
        )

    print("3D MULTI-TERMINAL TEST")

    print(f"Net: {routed_b.net_id}")

    print(
        f"Connected sinks: "
        f"{len(routed_b.connected_sinks)}/"
        f"{len(net_b.sinks)}"
    )

    for index, path in enumerate(routed_b.paths):

        print(f"\nPath {index + 1}:")

        for position in path:

            wire = routed_b.wires[position]

            component = (
                "Repeater"
                if wire.is_repeater
                else "Dust"
            )

            print(
                f"  {position}: "
                f"{component}, "
                f"strength={wire.signal_strength}"
            )

    print("\nROUTING SUMMARY")

    print(f"Paths: {len(routed_b.paths)}")
    print(f"Dust: {routed_b.dust_count}")
    print(f"Repeaters: {routed_b.repeater_count}")

    print(
        f"Maximum elevation: "
        f"{max(p[1] for p in routed_b.wires)}"
    )

    print(f"Physical blocks: {len(layout.blocks)}")

    assert len(routed_b.connected_sinks) == 2

    for sink in net_b.sinks:

        assert sink.access in routed_b.wires

        assert (
            routed_b.wires[sink.access].signal_strength > 0
        )

    print("\n3D multi-terminal validation passed.")

    export_structure(
        layout=layout,
        filename="build/test_3d_multi_terminal.nbt",
        reference_structure=(
            "cells/structures/java_26_3/not_01.nbt"
        )
    )


if __name__ == "__main__":
    main()