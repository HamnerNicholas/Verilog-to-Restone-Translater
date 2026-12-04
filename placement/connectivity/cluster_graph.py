import networkx as nx

from .graph import CellConnectivity
from .clustering import CellCluster


def build_cluster_graph(
    connectivity: CellConnectivity,
    clusters: list[CellCluster]
) -> nx.Graph:

    graph = nx.Graph()

    cluster_lookup = {}

    for cluster in clusters:

        graph.add_node(
            cluster.cluster_id,
            cells=cluster.cells.copy(),
            cell_count=len(cluster.cells),
            area=cluster.area,
            internal_weight=cluster.internal_weight
        )

        for name in cluster.cells:

            if name in cluster_lookup:
                raise ValueError(
                    f"Duplicate clustered cell: {name}"
                )

            cluster_lookup[name] = (
                cluster.cluster_id
            )

    if set(cluster_lookup) != set(
        connectivity.graph.nodes
    ):
        raise ValueError(
            "Incomplete cluster membership."
        )

    # Aggregate connections between clusters.
    for a, b, data in (
        connectivity.graph.edges(data=True)
    ):

        cluster_a = cluster_lookup[a]
        cluster_b = cluster_lookup[b]

        if cluster_a == cluster_b:
            continue

        if graph.has_edge(
            cluster_a,
            cluster_b
        ):

            edge = graph[cluster_a][cluster_b]

            edge["weight"] += data["weight"]

            edge["nets"].update(data["nets"])

        else:

            graph.add_edge(
                cluster_a,
                cluster_b,
                weight=data["weight"],
                nets=set(data["nets"])
            )

    return graph