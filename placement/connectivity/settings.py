from dataclasses import dataclass


@dataclass
class ConnectivityPlacementSettings:

    # Physical spacing.
    cell_spacing: int = 7
    margin: int = 6

    # Preferred layout width / depth ratio.
    aspect_ratio: float = 1.0

    # Desired maximum cells per initial cluster.
    target_cluster_size: int = 5

    # Placement objective weights.
    wirelength_weight: int = 10
    area_weight: int = 1

    # Soft preference for westward signal flow.
    direction_weight: int = 2

    # Solver configuration.
    solver_timeout: float = 5
    solver_workers: int = 8

    seed: int = 42

    # Global cluster placement.
    cluster_spacing: int = 12

    global_wirelength_weight: int = 10
    global_area_weight: int = 1
    global_direction_weight: int = 2
    global_io_weight: int = 10

    global_solver_timeout: float = 5

    cluster_resolution: float = 1.25

    # Standard cell orientation.
    rotate_cells: bool = False

    allowed_rotations: tuple[int, ...] = (
        0, 90, 180, 270
    )