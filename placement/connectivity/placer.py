from time import perf_counter

from mapping.mapped_netlist import MappedNetlist
from placement.placed_netlist import PlacedNetlist

from .settings import ConnectivityPlacementSettings
from .graph import build_connectivity_graph
from .clustering import build_clusters
from .local_placer import place_cluster

from .global_placer import (
    place_clusters,
    finalize_placement
)


def place_netlist_connectivity(
    mapped: MappedNetlist,
    settings: ConnectivityPlacementSettings | None = None
) -> PlacedNetlist:

    if settings is None:
        settings = ConnectivityPlacementSettings()

    if not mapped.cells:
        raise ValueError("No cells to place.")

    start_time = perf_counter()

    # =========================================
    # CONNECTIVITY ANALYSIS
    # =========================================

    print("\nCONNECTIVITY ANALYSIS")

    connectivity = build_connectivity_graph(
        mapped
    )

    print(f"Cells: {connectivity.cell_count}")
    print(f"Edges: {connectivity.edge_count}")

    # =========================================
    # CELL CLUSTERING
    # =========================================

    clusters = build_clusters(
        connectivity,
        resolution=settings.cluster_resolution
    )

    print(
        f"Cluster resolution: "
        f"{settings.cluster_resolution}"
    )

    print(
        f"Cluster sizes: "
        f"{[len(c.cells) for c in clusters]}"
    )

    print(f"Clusters: {len(clusters)}")

    # =========================================
    # LOCAL CLUSTER PLACEMENT
    # =========================================

    print("\nLOCAL CLUSTER PLACEMENT")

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

        print(
            f"Cluster {cluster.cluster_id}: "
            f"{len(cluster.cells)} cells, "
            f"{result.dimensions}, "
            f"HPWL={result.hpwl}, "
            f"{result.solver_status}"
        )

    # =========================================
    # GLOBAL CLUSTER PLACEMENT
    # =========================================

    print("\nGLOBAL CLUSTER PLACEMENT")

    global_result = place_clusters(
        mapped,
        local_placements,
        settings
    )

    placed = finalize_placement(
        mapped,
        global_result
    )

    # =========================================
    # PLACEMENT SUMMARY
    # =========================================

    elapsed = perf_counter() - start_time

    local_hpwl = sum(
        result.hpwl
        for result in local_placements.values()
    )

    width, height, depth = placed.dimensions

    print("\nCONNECTIVITY PLACEMENT SUMMARY")

    print(f"Cells: {len(mapped.cells)}")
    print(f"Clusters: {len(clusters)}")
    print(f"Dimensions: {placed.dimensions}")
    print(f"Area: {width * depth}")
    print(f"Local HPWL: {local_hpwl}")

    print(
        f"Inter-cluster HPWL: "
        f"{global_result.hpwl}"
    )

    print(
        f"Solver status: "
        f"{global_result.solver_status}"
    )

    print(f"Placement time: {elapsed:.3f}s")

    return placed