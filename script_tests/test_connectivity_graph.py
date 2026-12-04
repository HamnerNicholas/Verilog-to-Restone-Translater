from pathlib import Path

import networkx as nx
import matplotlib.pyplot as plt

from cells.library import CellLibrary

from synthesis.yosys_interface import synthesize
from synthesis.netlist_parser import parse_netlist

from mapping.technology_mapper import map_netlist

from placement.connectivity.graph import (
    build_connectivity_graph
)

from placement.connectivity.clustering import (
    build_clusters
)

from placement.connectivity.cluster_graph import (
    build_cluster_graph
)

from placement.connectivity.local_placer import (
    place_cluster
)

from placement.connectivity.settings import (
    ConnectivityPlacementSettings
)

from placement.connectivity.global_placer import (
    place_clusters,
    finalize_placement
)

from placement.connectivity.io_placer import (
    optimize_io_placement,
    collect_terminal_targets
)

# =============================================
# TEST CONFIGURATION
# =============================================

INPUT_FILE = "tests/adder_16bit.v"
TOP_MODULE = "adder_16bit"

NETLIST_FILE = "build/adder_16bit.json"

LIBRARY_PATH = "cells/definitions/java_26_3"

GRAPH_OUTPUT = "build/connectivity_graph.png"

SHOW_GRAPH = True


def main():

    Path("build").mkdir(
        parents=True,
        exist_ok=True
    )

    # =========================================
    # SYNTHESIS
    # =========================================

    print("\n[1/6] SYNTHESIS")

    synthesize(
        INPUT_FILE,
        TOP_MODULE,
        NETLIST_FILE
    )

    # =========================================
    # NETLIST PARSING
    # =========================================

    print("\n[2/6] NETLIST PARSING")

    netlist = parse_netlist(
        NETLIST_FILE,
        TOP_MODULE
    )

    print(f"Module: {netlist.name}")
    print(f"Ports: {len(netlist.ports)}")
    print(f"Cells: {len(netlist.cells)}")
    print(f"Nets: {len(netlist.nets)}")

    # =========================================
    # TECHNOLOGY MAPPING
    # =========================================

    print("\n[3/6] TECHNOLOGY MAPPING")

    library = CellLibrary()

    library.load(LIBRARY_PATH)

    mapped = map_netlist(
        netlist,
        library
    )

    print(f"Mapped cells: {len(mapped.cells)}")

    # =========================================
    # CONNECTIVITY GRAPH
    # =========================================

    print("\n[4/6] CONNECTIVITY GRAPH")
    print("=" * 50)

    connectivity = build_connectivity_graph(
        mapped
    )

    print("\nCLUSTER RESOLUTION BENCHMARK")
    print("=" * 50)

    for resolution in (
        1.0,
        1.1,
        1.25,
        1.5,
        1.75,
        2.0
    ):

        test_clusters = build_clusters(
            connectivity,
            resolution=resolution
        )

        sizes = [
            len(cluster.cells)
            for cluster in test_clusters
        ]

        print(
            f"Resolution: {resolution:.2f} | "
            f"Clusters: {len(test_clusters)} | "
            f"Sizes: {sizes}"
        )

    return

    graph = connectivity.graph

    print(
        f"Cells: {connectivity.cell_count}"
    )

    print(
        f"Edges: {connectivity.edge_count}"
    )

    print(
        f"Connected nets: "
        f"{len(connectivity.net_cells)}"
    )

    print(
        f"External inputs: "
        f"{len(connectivity.external_inputs)}"
    )

    print(
        f"External outputs: "
        f"{len(connectivity.external_outputs)}"
    )

    

    # =========================================
    # INDIVIDUAL CELL CONNECTIVITY
    # =========================================

    print("\nCELL CONNECTIVITY")

    for name in graph.nodes:

        instance = mapped.cells[name]

        print(
            f"\n{name} "
            f"({instance.physical_cell.name})"
        )

        neighbors = sorted(
            graph[name].items(),
            key=lambda item: (
                -item[1]["weight"],
                item[0]
            )
        )

        print(
            f"  Connections: {len(neighbors)}"
        )

        print(
            f"  Weighted degree: "
            f"{graph.degree(name, weight='weight'):.2f}"
        )

        for neighbor, data in neighbors:

            cell_type = (
                mapped.cells[neighbor]
                .physical_cell.name
            )

            print(
                f"  {neighbor} ({cell_type})"
            )

            print(
                f"    Weight: "
                f"{data['weight']:.2f}"
            )

            print(
                f"    Nets: {data['nets']}"
            )

    # =========================================
    # EXTERNAL INPUT CONNECTIVITY
    # =========================================

    print("\nEXTERNAL INPUT CONNECTIVITY")

    for key, members in sorted(
        connectivity.external_inputs.items()
    ):

        name, index = key

        print(f"\n{name}[{index}]")

        print(
            f"  Connected cells: {len(members)}"
        )

        for member in sorted(members):

            cell_type = (
                mapped.cells[member]
                .physical_cell.name
            )

            print(
                f"  {member} ({cell_type})"
            )

    # =========================================
    # EXTERNAL OUTPUT CONNECTIVITY
    # =========================================

    print("\nEXTERNAL OUTPUT CONNECTIVITY")

    for key, members in sorted(
        connectivity.external_outputs.items()
    ):

        name, index = key

        print(f"\n{name}[{index}]")

        for member in sorted(members):

            cell_type = (
                mapped.cells[member]
                .physical_cell.name
            )

            print(
                f"  {member} ({cell_type})"
            )

    # =========================================
    # CELL CLUSTERING
    # =========================================

    print("\n[5/6] CELL CLUSTERING")
    print("=" * 50)

    clusters = build_clusters(
        connectivity
    )

    print(f"Clusters: {len(clusters)}")

    assigned = []
    cluster_lookup = {}

    for cluster in clusters:

        print(
            f"\nCluster {cluster.cluster_id}"
        )

        print(
            f"  Cells: {len(cluster.cells)}"
        )

        print(
            f"  Cell area: {cluster.area}"
        )

        print(
            f"  Internal weight: "
            f"{cluster.internal_weight:.2f}"
        )

        print(
            f"  External weight: "
            f"{cluster.external_weight:.2f}"
        )

        for name in cluster.cells:

            assigned.append(name)

            cluster_lookup[name] = (
                cluster.cluster_id
            )

            cell_type = (
                mapped.cells[name]
                .physical_cell.name
            )

            print(
                f"    {name} ({cell_type})"
            )

    # =========================================
    # GRAPH AND CLUSTER VALIDATION
    # =========================================

    print("\nCONNECTIVITY VALIDATION")

    assert set(graph.nodes) == set(mapped.cells), (
        "Graph contains missing or unknown cells."
    )

    assert len(assigned) == len(set(assigned)), (
        "Duplicate cluster membership."
    )

    assert set(assigned) == set(mapped.cells), (
        "Missing or unknown clustered cells."
    )

    assert nx.number_of_selfloops(graph) == 0, (
        "Unexpected graph self-loops."
    )

    for a, b, data in graph.edges(data=True):

        assert data["weight"] > 0, (
            f"Invalid edge weight: {a} -> {b}"
        )

        assert data["nets"], (
            f"Edge has no associated nets: {a} -> {b}"
        )

    print("Graph membership: PASS")
    print("Cluster membership: PASS")
    print("Edge validation: PASS")
    print("Connectivity validation passed.")

    # =========================================
    # INTER-CLUSTER CONNECTIVITY
    # =========================================

    print("\nINTER-CLUSTER CONNECTIVITY")

    cluster_edges = {}

    for a, b, data in graph.edges(data=True):

        cluster_a = cluster_lookup[a]
        cluster_b = cluster_lookup[b]

        if cluster_a == cluster_b:
            continue

        key = tuple(
            sorted((cluster_a, cluster_b))
        )

        cluster_edges[key] = (
            cluster_edges.get(key, 0.0)
            + data["weight"]
        )

    for (a, b), weight in sorted(
        cluster_edges.items()
    ):

        print(
            f"Cluster {a} <-> Cluster {b}: "
            f"Weight={weight:.2f}"
        )

    # =========================================
    # CONNECTIVITY STATISTICS
    # =========================================

    total_weight = sum(
        data["weight"]
        for _, _, data in graph.edges(data=True)
    )

    internal_weight = sum(
        cluster.internal_weight
        for cluster in clusters
    )

    external_weight = sum(
        cluster_edges.values()
    )

    internal_percentage = (
        100 * internal_weight / total_weight
        if total_weight > 0
        else 0.0
    )

    average_cluster_size = (
        len(mapped.cells) / len(clusters)
        if clusters
        else 0.0
    )

    print("\nCONNECTIVITY SUMMARY")
    print("=" * 50)

    print(f"Module: {netlist.name}")
    print(f"Cells: {len(mapped.cells)}")
    print(f"Graph edges: {graph.number_of_edges()}")
    print(f"Clusters: {len(clusters)}")

    print(
        f"Average cluster size: "
        f"{average_cluster_size:.2f}"
    )

    print(
        f"Largest cluster: "
        f"{max((len(c.cells) for c in clusters), default=0)}"
    )

    print(
        f"Total connectivity weight: "
        f"{total_weight:.2f}"
    )

    print(
        f"Internal connectivity weight: "
        f"{internal_weight:.2f}"
    )

    print(
        f"Inter-cluster connectivity weight: "
        f"{external_weight:.2f}"
    )

    print(
        f"Internal connectivity: "
        f"{internal_percentage:.2f}%"
    )

    print(
        f"Connected components: "
        f"{nx.number_connected_components(graph)}"
    )

    if graph.number_of_edges() > 0:

        modularity = nx.community.modularity(
            graph,
            [
                set(cluster.cells)
                for cluster in clusters
            ],
            weight="weight"
        )

        print(
            f"Clustering modularity: "
            f"{modularity:.4f}"
        )

    # =========================================
    # GRAPH VISUALIZATION
    # =========================================

    print("\n[6/6] GRAPH VISUALIZATION")

    positions = nx.spring_layout(
        graph,
        weight="weight",
        seed=42,
        iterations=200
    )

    # Give every cell a unique display label.
    labels = {}

    for index, name in enumerate(graph.nodes):

        cell_type = (
            mapped.cells[name]
            .physical_cell.name
        )

        labels[name] = (
            f"{cell_type}\n#{index}"
        )

    colors = [
        cluster_lookup[name]
        for name in graph.nodes
    ]

    edge_widths = [
        1.5 * data["weight"]
        for _, _, data in graph.edges(
            data=True
        )
    ]

    plt.figure(figsize=(16, 12))

    nx.draw_networkx(
        graph,
        pos=positions,
        labels=labels,
        node_color=colors,
        cmap=plt.cm.tab20,
        node_size=1400,
        width=edge_widths,
        font_size=7,
        edge_color="gray"
    )

    plt.title(
        f"Standard Cell Connectivity Graph\n"
        f"{netlist.name} | "
        f"{len(mapped.cells)} cells | "
        f"{len(clusters)} clusters"
    )

    plt.axis("off")
    plt.tight_layout()

    plt.savefig(
        GRAPH_OUTPUT,
        dpi=200,
        bbox_inches="tight"
    )

    print(f"Graph saved to: {GRAPH_OUTPUT}")

    if SHOW_GRAPH:
        plt.show()

    plt.close()

    print("\nCLUSTER GRAPH")

    cluster_graph = build_cluster_graph(
        connectivity,
        clusters
    )

    print(
        f"Nodes: "
        f"{cluster_graph.number_of_nodes()}"
    )

    print(
        f"Edges: "
        f"{cluster_graph.number_of_edges()}"
    )

    for a, b, data in (
        cluster_graph.edges(data=True)
    ):

        print(
            f"Cluster {a} <-> Cluster {b}"
        )

        print(
            f"  Weight: {data['weight']:.2f}"
        )

        print(f"  Nets: {data['nets']}")

    positions = nx.spring_layout(
        cluster_graph,
        weight="weight",
        seed=42,
        iterations=200
    )

    labels = {
        node: (
            f"Cluster {node}\n"
            f"{data['cell_count']} cells"
        )
        for node, data in (
            cluster_graph.nodes(data=True)
        )
    }

    node_sizes = [
        500 * data["cell_count"]
        for _, data in (
            cluster_graph.nodes(data=True)
        )
    ]

    edge_labels = {
        (a, b): f"{data['weight']:.2f}"
        for a, b, data in (
            cluster_graph.edges(data=True)
        )
    }

    plt.figure(figsize=(12, 8))

    nx.draw_networkx(
        cluster_graph,
        pos=positions,
        labels=labels,
        node_size=node_sizes,
        node_color=list(cluster_graph.nodes),
        cmap=plt.cm.tab20,
        font_size=10
    )

    nx.draw_networkx_edge_labels(
        cluster_graph,
        pos=positions,
        edge_labels=edge_labels
    )

    plt.title("Coarsened Connectivity Graph")
    plt.axis("off")
    plt.tight_layout()

    plt.savefig(
        "build/cluster_graph.png",
        dpi=200
    )

    if SHOW_GRAPH:
        plt.show()

    plt.close()

    print("\nLOCAL CLUSTER PLACEMENT")
    print("=" * 50)

    settings = ConnectivityPlacementSettings(
        cell_spacing=5,
        solver_timeout=30.0,
        solver_workers=1
    )

    local_placements = {}

    for cluster in clusters:

        result = place_cluster(
            mapped,
            cluster,
            settings
        )

        local_placements[
            cluster.cluster_id
        ] = result

        print(f"\nCluster {cluster.cluster_id}")

        print(
            f"  Cells: {len(cluster.cells)}"
        )

        print(
            f"  Dimensions: {result.dimensions}"
        )

        print(f"  HPWL: {result.hpwl}")

        print(
            f"  Objective: {result.objective}"
        )

        print(
            f"  Solver status: {result.solver_status}"
        )

        for name, origin in result.origins.items():

            cell_type = (
                mapped.cells[name]
                .physical_cell.name
            )

            print(
                f"    {cell_type}: {origin}"
            )

    print("\nLOCAL PLACEMENT COMPLETE")

    print("\nGLOBAL CLUSTER PLACEMENT")
    print("=" * 50)

    global_result = place_clusters(
        mapped,
        local_placements,
        settings
    )

    print(
        f"Dimensions: {global_result.dimensions}"
    )

    print(
        f"Inter-cluster HPWL: {global_result.hpwl}"
    )

    print(
        f"Objective: {global_result.objective}"
    )

    print(
        f"Solver status: {global_result.solver_status}"
    )

    print("\nCLUSTER ORIGINS")

    for cluster_id, origin in sorted(
        global_result.cluster_origins.items()
    ):

        print(
            f"Cluster {cluster_id}: {origin}"
        )

    placed = finalize_placement(
        mapped,
        global_result
    )

    print("\nADAPTIVE I/O PLACEMENT")
    print("=" * 50)

    io_result = optimize_io_placement(
        placed,
        spacing=5
    )

    input_targets, output_targets = (
        collect_terminal_targets(placed)
    )

    print("\nINPUT TERMINALS")

    for key, z in sorted(
        io_result.input_positions.items(),
        key=lambda item: item[1]
    ):

        name, index = key

        print(
            f"  {name}[{index}]: "
            f"Z={z}, "
            f"Targets={input_targets[key]}"
        )

    print("\nOUTPUT TERMINALS")

    for key, z in sorted(
        io_result.output_positions.items(),
        key=lambda item: item[1]
    ):

        name, index = key

        print(
            f"  {name}[{index}]: "
            f"Z={z}, "
            f"Targets={output_targets[key]}"
        )

    # Calculate original fixed-spacing cost.
    original_input_cost = sum(
        abs(2 + slot * 5 - target)
        for slot, targets in enumerate(
            input_targets.values()
        )
        for target in targets
    )

    original_output_cost = sum(
        abs(2 + slot * 5 - target)
        for slot, targets in enumerate(
            output_targets.values()
        )
        for target in targets
    )

    original_cost = (
        original_input_cost
        + original_output_cost
    )

    optimized_cost = (
        io_result.input_cost
        + io_result.output_cost
    )

    print("\nI/O PLACEMENT SUMMARY")

    print(
        f"Inputs: "
        f"{len(io_result.input_positions)}"
    )

    print(
        f"Outputs: "
        f"{len(io_result.output_positions)}"
    )

    print(f"Depth: {io_result.depth}")

    print(
        f"Original Z-distance: {original_cost}"
    )

    print(
        f"Optimized Z-distance: {optimized_cost}"
    )

    if original_cost > 0:

        reduction = (
            100
            * (original_cost - optimized_cost)
            / original_cost
        )

        print(
            f"Z-distance reduction: "
            f"{reduction:.2f}%"
        )

    print("\nAdaptive I/O placement complete.")

    print("\nFINAL CELL POSITIONS")

    for name, instance in mapped.cells.items():

        print(
            f"{name} "
            f"({instance.physical_cell.name}): "
            f"{instance.origin}"
        )

    width, height, depth = placed.dimensions

    print("\nPLACEMENT SUMMARY")
    print(f"Cells: {len(mapped.cells)}")
    print(f"Clusters: {len(clusters)}")
    print(f"Dimensions: {placed.dimensions}")
    print(f"Area: {width * depth}")
    print(f"Volume: {width * height * depth}")

    print("\nPlacement validation passed.")

    from matplotlib.patches import Rectangle

    fig, ax = plt.subplots(
        figsize=(14, 10)
    )

    colors = plt.cm.tab20

    for cluster_id, placement in (
        local_placements.items()
    ):

        gx, _, gz = (
            global_result.cluster_origins[cluster_id]
        )

        dx, _, dz = placement.dimensions

        color = colors(cluster_id % 20)

        ax.add_patch(
            Rectangle(
                (gx, gz),
                dx,
                dz,
                facecolor=color,
                edgecolor=color,
                alpha=0.15,
                linestyle="--",
                linewidth=2
            )
        )

        for name in placement.origins:

            instance = mapped.cells[name]

            x, _, z = instance.origin

            w, _, d = (
                instance.physical_cell.dimensions
            )

            ax.add_patch(
                Rectangle(
                    (x, z),
                    w,
                    d,
                    facecolor=color,
                    edgecolor="black",
                    alpha=0.8
                )
            )

            ax.text(
                x + w / 2,
                z + d / 2,
                instance.physical_cell.name,
                ha="center",
                va="center",
                fontsize=6
            )

        ax.text(
            gx + dx / 2,
            gz - 1,
            f"Cluster {cluster_id}",
            ha="center",
            fontsize=9
        )

        input_clearance = 8

    io_width = width + input_clearance

    input_x = io_width - 3
    output_x = 1

    # Draw input terminals.
    for key, z in (
        io_result.input_positions.items()
    ):

        name, index = key

        ax.add_patch(
            Rectangle(
                (input_x, z),
                3,
                1,
                facecolor="royalblue",
                edgecolor="black"
            )
        )

        ax.text(
            input_x + 4,
            z + 0.5,
            f"{name}[{index}]",
            va="center",
            fontsize=7
        )

    # Draw output terminals.
    for key, z in (
        io_result.output_positions.items()
    ):

        name, index = key

        ax.add_patch(
            Rectangle(
                (output_x - 1, z),
                2,
                1,
                facecolor="gold",
                edgecolor="black"
            )
        )

        ax.text(
            output_x - 2,
            z + 0.5,
            f"{name}[{index}]",
            ha="right",
            va="center",
            fontsize=7
        )

    ax.set_xlim(-10, io_width + 15)

    ax.set_ylim(
        0,
        max(depth, io_result.depth)
    )

    ax.set_aspect("equal")
    ax.invert_yaxis()

    ax.set_xlabel("X coordinate")
    ax.set_ylabel("Z coordinate")

    ax.set_title(
        "Connectivity-Driven Physical Placement"
    )

    ax.grid(alpha=0.15)

    plt.tight_layout()

    plt.savefig(
        "build/adaptive_io_placement.png",
        dpi=200
    )

    if SHOW_GRAPH:
        plt.show()

    plt.close()

    print("\nCONNECTIVITY TEST COMPLETE")


if __name__ == "__main__":
    main()