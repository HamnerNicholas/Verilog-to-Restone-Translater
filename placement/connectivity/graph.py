from dataclasses import dataclass, field
from itertools import combinations

import networkx as nx

from synthesis.netlist import BitID
from mapping.mapped_netlist import MappedNetlist


@dataclass
class CellConnectivity:

    graph: nx.Graph

    net_cells: dict[BitID, set[str]] = field(
        default_factory=dict
    )

    @property
    def cell_count(self) -> int:

        return self.graph.number_of_nodes()

    @property
    def edge_count(self) -> int:

        return self.graph.number_of_edges()

def extract_net_cells(
    mapped: MappedNetlist
) -> dict[BitID, set[str]]:

    net_cells = {}

    for net_id, net in (
        mapped.logical_netlist.nets.items()
    ):

        # Ignore unused signals.
        if not net.sinks:
            continue

        members = set()

        for pin in (*net.drivers, *net.sinks):

            # External ports are not physical
            # standard cell instances.
            if pin.is_external:
                continue

            if pin.owner not in mapped.cells:

                raise ValueError(
                    f"Unknown cell {pin.owner} "
                    f"on net {net_id}"
                )

            members.add(pin.owner)

        if members:
            net_cells[net_id] = members

    return net_cells

def build_connectivity_graph(
    mapped: MappedNetlist,
    net_cells: dict[BitID, set[str]]
) -> CellConnectivity:

    graph = nx.Graph()

    # Register every mapped cell.
    for name, instance in mapped.cells.items():

        dx, dy, dz = (
            instance.physical_cell.dimensions
        )

        graph.add_node(
            name,
            width=dx,
            height=dy,
            depth=dz,
            area=dx * dz,
            volume=dx * dy * dz,
            cell_type=instance.physical_cell.name
        )

    # Convert each multi-terminal net into
    # weighted pairwise cell connections.
    for net_id, cells in net_cells.items():

        names = sorted(cells)

        if len(names) < 2:
            continue

        for name in names:

            if name not in graph:

                raise ValueError(
                    f"Unknown mapped cell: {name}"
                )

        weight = 1.0 / (len(names) - 1)

        for a, b in combinations(names, 2):

            if graph.has_edge(a, b):

                graph[a][b]["weight"] += weight

                graph[a][b]["nets"].add(net_id)

            else:

                graph.add_edge(
                    a,
                    b,
                    weight=weight,
                    nets={net_id}
                )

    return CellConnectivity(
        graph=graph,
        net_cells=net_cells
    )

from dataclasses import dataclass, field
from itertools import combinations

import networkx as nx

from synthesis.netlist import BitID
from mapping.mapped_netlist import MappedNetlist


@dataclass
class CellConnectivity:

    graph: nx.Graph

    net_cells: dict[BitID, set[str]] = field(
        default_factory=dict
    )

    external_inputs: dict[
        tuple[str, int], set[str]
    ] = field(default_factory=dict)

    external_outputs: dict[
        tuple[str, int], set[str]
    ] = field(default_factory=dict)

    @property
    def cell_count(self) -> int:

        return self.graph.number_of_nodes()

    @property
    def edge_count(self) -> int:

        return self.graph.number_of_edges()


def extract_net_cells(
    mapped: MappedNetlist
) -> dict[BitID, set[str]]:

    net_cells = {}

    for net_id, net in (
        mapped.logical_netlist.nets.items()
    ):

        if not net.sinks:
            continue

        members = set()

        for pin in (*net.drivers, *net.sinks):

            if pin.is_external:
                continue

            if pin.owner not in mapped.cells:

                raise ValueError(
                    f"Unknown cell {pin.owner} "
                    f"on net {net_id}"
                )

            members.add(pin.owner)

        if members:
            net_cells[net_id] = members

    return net_cells


def extract_external_connections(
    mapped: MappedNetlist,
    net_cells: dict[BitID, set[str]]
):

    inputs = {}
    outputs = {}

    for net_id, net in (
        mapped.logical_netlist.nets.items()
    ):

        if not net.sinks:
            continue

        members = net_cells.get(
            net_id,
            set()
        )

        # External drivers are circuit inputs.
        for pin in net.drivers:

            if pin.is_external:

                key = (
                    pin.port,
                    pin.bit_index
                )

                inputs.setdefault(
                    key, set()
                ).update(members)

        # External sinks are circuit outputs.
        for pin in net.sinks:

            if pin.is_external:

                key = (
                    pin.port,
                    pin.bit_index
                )

                outputs.setdefault(
                    key, set()
                ).update(
                    driver.owner
                    for driver in net.drivers
                    if not driver.is_external
                )

    return inputs, outputs


def build_connectivity_graph(
    mapped: MappedNetlist
) -> CellConnectivity:

    graph = nx.Graph()

    net_cells = extract_net_cells(mapped)

    inputs, outputs = (
        extract_external_connections(
            mapped,
            net_cells
        )
    )

    # Register every mapped cell.
    for name, instance in sorted(
        mapped.cells.items()
    ):

        dx, dy, dz = (
            instance.physical_cell.dimensions
        )

        graph.add_node(
            name,
            width=dx,
            height=dy,
            depth=dz,
            area=dx * dz,
            volume=dx * dy * dz,
            cell_type=instance.physical_cell.name
        )

    # Construct weighted cell connections.
    for net_id, cells in net_cells.items():

        names = sorted(cells)

        if len(names) < 2:
            continue

        weight = 1.0 / (len(names) - 1)

        for a, b in combinations(names, 2):

            if graph.has_edge(a, b):

                graph[a][b]["weight"] += weight

                graph[a][b]["nets"].add(net_id)

            else:

                graph.add_edge(
                    a,
                    b,
                    weight=weight,
                    nets={net_id}
                )

    return CellConnectivity(
        graph=graph,
        net_cells=net_cells,
        external_inputs=inputs,
        external_outputs=outputs
    )