from copy import deepcopy
from dataclasses import dataclass, field

from synthesis.netlist import BitID
from physical.layout import PhysicalLayout

from .routing_grid import RoutingGrid
from .endpoints import RoutingNet
from .routed_netlist import RoutedNet
from .router import route_net
from .astar import manhattan_distance

from routing.three_d.router import route_net_3d

from routing.three_d.settings import (
    Routing3DSettings
)

@dataclass
class RoutingResult:

    routed_nets: dict[BitID, RoutedNet] = field(
        default_factory=dict
    )

    failed_nets: dict[BitID, str] = field(
        default_factory=dict
    )

    @property
    def success(self) -> bool:

        return not self.failed_nets

    @property
    def total_dust(self) -> int:

        return sum(
            net.dust_count
            for net in self.routed_nets.values()
        )

    @property
    def total_repeaters(self) -> int:

        return sum(
            net.repeater_count
            for net in self.routed_nets.values()
        )
    
def route_transaction(
    layout: PhysicalLayout,
    grid: RoutingGrid,
    net: RoutingNet,
    routing_mode: str = "2d",
    routing_settings: Routing3DSettings | None = None
) -> RoutedNet:

    trial_layout = deepcopy(layout)
    trial_grid = deepcopy(grid)

    # Select the routing engine.
    if routing_mode == "2d":

        routed = route_net(
            trial_layout,
            trial_grid,
            net
        )

    elif routing_mode == "3d":

        routed = route_net_3d(
            trial_layout,
            trial_grid,
            net,
            routing_settings
        )

    else:

        raise ValueError(
            f"Unsupported routing mode: {routing_mode}"
        )

    # Ensure every destination was connected.
    if len(routed.connected_sinks) != len(net.sinks):

        raise RuntimeError(
            f"Incomplete routing for net {net.net_id}"
        )

    # Commit physical geometry.
    layout.blocks = trial_layout.blocks

    # Commit routing occupancy.
    grid.occupied = trial_grid.occupied
    grid.routed = trial_grid.routed

    # Commit 3D routing reservations.
    grid.route_supports = trial_grid.route_supports
    grid.reserved_air = trial_grid.reserved_air

    return routed

def estimate_net_length(net: RoutingNet) -> int:

    return sum(
        manhattan_distance(
            net.source.access,
            sink.access
        )
        for sink in net.sinks
    )


def order_nets(
    routing_nets: dict[BitID, RoutingNet],
    strategy: str
) -> list[RoutingNet]:

    nets = list(routing_nets.values())

    if strategy == "longest_first":

        return sorted(
            nets,
            key=estimate_net_length,
            reverse=True
        )

    elif strategy == "shortest_first":

        return sorted(
            nets,
            key=estimate_net_length
        )

    elif strategy == "fanout_first":

        return sorted(
            nets,
            key=lambda net: (
                -len(net.sinks),
                -estimate_net_length(net)
            )
        )

    else:

        raise ValueError(
            f"Unknown routing strategy: {strategy}"
        )

def route_all_nets(
    layout: PhysicalLayout,
    grid: RoutingGrid,
    routing_nets: dict[BitID, RoutingNet],
    strategy: str = "longest_first",
    seed: int = 0,
    routing_mode: str = "2d",
    routing_settings: Routing3DSettings | None = None,
    net_order: list[BitID] | None = None
) -> RoutingResult:

    if routing_mode not in ("2d", "3d"):

        raise ValueError(
            f"Invalid routing mode: {routing_mode}"
        )

    if routing_mode == "3d":

        if routing_settings is None:
            routing_settings = Routing3DSettings()

        if layout.dimensions != grid.dimensions:

            raise ValueError(
                "Layout and routing grid dimensions differ."
            )

        if layout.dimensions[1] != routing_settings.height:

            raise ValueError(
                "Incorrect 3D routing height."
            )    

    result = RoutingResult()

    if net_order is not None:

        if (
            len(net_order) != len(routing_nets)
            or set(net_order) != set(routing_nets)
        ):
            raise ValueError("Invalid custom net order.")

        ordered_nets = [
            routing_nets[net_id]
            for net_id in net_order
        ]

    else:

        ordered_nets = order_nets(
            routing_nets,
            strategy
        )

    print(f"\nRouting strategy: {strategy}")
    print(f"Routing mode: {routing_mode}")

    for index, net in enumerate(ordered_nets):

        print(
            f"\n[{index + 1}/{len(ordered_nets)}] "
            f"Routing net {net.net_id}: {net.names}"
        )

        try:

            routed = route_transaction(
                layout,
                grid,
                net,
                routing_mode=routing_mode,
                routing_settings=routing_settings
            )

            result.routed_nets[net.net_id] = routed

            print("  SUCCESS")

            print(
                f"  Sinks: "
                f"{len(routed.connected_sinks)}"
                f"/{len(net.sinks)}"
            )

            print(f"  Dust: {routed.dust_count}")
            print(f"  Repeaters: {routed.repeater_count}")

        except (RuntimeError, ValueError) as error:

            result.failed_nets[net.net_id] = str(error)

            print(f"  FAILED: {error}")

    return result