from dataclasses import dataclass

import networkx as nx

from .graph import CellConnectivity


@dataclass
class CellCluster:

    cluster_id: int

    cells: list[str]

    area: int

    internal_weight: float

    external_weight: float


def build_clusters(
    connectivity: CellConnectivity,
    resolution: float = 1.0
) -> list[CellCluster]:

    graph = connectivity.graph

    if graph.number_of_nodes() == 0:
        return []

    if graph.number_of_edges() == 0:

        communities = [
            {name}
            for name in graph.nodes
        ]

    else:

        communities = (
            nx.community.greedy_modularity_communities(
                graph,
                weight="weight",
                resolution=resolution
            )
        )

    # Stable ordering for reproducible results.
    communities = sorted(
        communities,
        key=lambda cells: (
            -len(cells),
            tuple(sorted(cells))
        )
    )

    clusters = []

    for cluster_id, community in enumerate(
        communities
    ):

        members = set(community)

        area = sum(
            graph.nodes[name]["area"]
            for name in members
        )

        internal_weight = 0.0
        external_weight = 0.0

        for a, b, data in graph.edges(data=True):

            a_inside = a in members
            b_inside = b in members

            weight = data["weight"]

            if a_inside and b_inside:

                internal_weight += weight

            elif a_inside or b_inside:

                external_weight += weight

        clusters.append(
            CellCluster(
                cluster_id=cluster_id,
                cells=sorted(members),
                area=area,
                internal_weight=internal_weight,
                external_weight=external_weight
            )
        )

    return clusters