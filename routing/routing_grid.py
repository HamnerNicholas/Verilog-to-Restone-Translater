from dataclasses import dataclass, field

from cells.cell import Position
from synthesis.netlist import BitID

from physical.layout import PhysicalLayout
from placement.placed_netlist import PlacedNetlist

from .endpoints import RoutingNet


@dataclass
class RoutingGrid:

    dimensions: Position

    occupied: set[Position] = field(
        default_factory=set
    )

    reserved: set[Position] = field(
        default_factory=set
    )

    keepout: set[Position] = field(
        default_factory=set
    )

    pin_access: dict[Position, BitID] = field(
        default_factory=dict
    )

    routed: dict[Position, BitID] = field(
        default_factory=dict
    )

    route_supports: dict[Position, BitID] = field(
        default_factory=dict
    )

    reserved_air: set[Position] = field(
        default_factory=set
    )

    escape_channels: dict[Position, BitID] = field(
        default_factory=dict
    )

    def in_bounds(self, position: Position) -> bool:

        x, y, z = position
        width, height, depth = self.dimensions

        return (
            0 <= x < width
            and 0 <= y < height
            and 0 <= z < depth
        )

    def is_available(
        self,
        position: Position,
        net_id: BitID
    ) -> bool:

        if not self.in_bounds(position):
            return False

        if position in self.reserved:
            return False

        if position in self.keepout:
            return False

        if position in self.occupied:
            return False

        if self.pin_access.get(position, net_id) != net_id:
            return False

        if self.routed.get(position, net_id) != net_id:
            return False

        if position in self.reserved_air:
            return False

        return True

def build_routing_grid(
    placed: PlacedNetlist,
    layout: PhysicalLayout,
    routing_nets: dict[BitID, RoutingNet]
) -> RoutingGrid:

    grid = RoutingGrid(
        dimensions=layout.dimensions
    )

    # Reserve existing physical blocks.
    grid.occupied.update(
        layout.blocks.keys()
    )

    # Reserve complete standard cell footprints.
    for instance in placed.mapped_netlist.cells.values():

        ox, oy, oz = instance.origin

        dx, dy, dz = (
            instance.physical_cell.dimensions
        )

        for x in range(ox, ox + dx):
            for y in range(oy, oy + dy):
                for z in range(oz, oz + dz):

                    grid.reserved.add(
                        (x, y, z)
                    )

        # Import cell-specific keepout regions.
        for kx, ky, kz in instance.physical_cell.keepout:

            grid.keepout.add((
                ox + kx,
                oy + ky,
                oz + kz
            ))

    # Reserve routing access points.
    for net in routing_nets.values():

        endpoints = [
            net.source,
            *net.sinks
        ]

        for endpoint in endpoints:

            position = endpoint.access

            if not grid.in_bounds(position):
                raise ValueError(
                    f"Access outside layout: {position}"
                )

            if (
                position in grid.occupied
                or position in grid.reserved
                or position in grid.keepout
            ):
                raise ValueError(
                    f"Blocked pin access: {position}"
                )

            if position in grid.pin_access:

                if grid.pin_access[position] != net.net_id:
                    raise ValueError(
                        f"Conflicting pin access: {position}"
                    )

            grid.pin_access[position] = net.net_id

    return grid