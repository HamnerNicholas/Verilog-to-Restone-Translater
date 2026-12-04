from dataclasses import dataclass

from cells.cell import Position


@dataclass
class ClusterPlacement:

    cluster_id: int

    origins: dict[str, Position]

    dimensions: Position

    hpwl: int

    objective: float

    solver_status: str

from math import ceil, sqrt

from ortools.sat.python import cp_model

from mapping.mapped_netlist import MappedNetlist

from .clustering import CellCluster
from .settings import ConnectivityPlacementSettings


def place_cluster(
    mapped: MappedNetlist,
    cluster: CellCluster,
    settings: ConnectivityPlacementSettings
) -> ClusterPlacement:

    if not cluster.cells:
        raise ValueError("Cannot place empty cluster.")

    spacing = settings.cell_spacing

    if spacing < 1:
        raise ValueError("Cell spacing must be positive.")

    model = cp_model.CpModel()

    members = set(cluster.cells)

    # Calculate a conservative placement boundary.
    padded_area = 0
    total_width = 0
    total_depth = 0

    for name in cluster.cells:

        dx, dy, dz = (
            mapped.cells[name]
            .physical_cell.dimensions
        )

        padded_area += (
            (dx + spacing)
            * (dz + spacing)
        )

        total_width += dx + spacing
        total_depth += dz + spacing

    # Allow enough space for alternative arrangements.
    side = ceil(sqrt(padded_area)) * 2

    width_limit = max(side, total_width)
    depth_limit = max(side, total_depth)

    x_vars = {}
    z_vars = {}

    x_intervals = []
    z_intervals = []

    x_ends = []
    z_ends = []

    max_height = 0

    # =========================================
    # CELL POSITION VARIABLES
    # =========================================

    for index, name in enumerate(cluster.cells):

        instance = mapped.cells[name]

        dx, dy, dz = (
            instance.physical_cell.dimensions
        )

        x = model.new_int_var(
            0,
            width_limit - dx - spacing,
            f"x_{index}"
        )

        z = model.new_int_var(
            0,
            depth_limit - dz - spacing,
            f"z_{index}"
        )

        x_vars[name] = x
        z_vars[name] = z

        x_intervals.append(
            model.new_fixed_size_interval_var(
                x,
                dx + spacing,
                f"x_interval_{index}"
            )
        )

        z_intervals.append(
            model.new_fixed_size_interval_var(
                z,
                dz + spacing,
                f"z_interval_{index}"
            )
        )

        x_ends.append(x + dx)
        z_ends.append(z + dz)

        max_height = max(max_height, dy)

    # =========================================
    # NON-OVERLAP CONSTRAINT
    # =========================================

    model.add_no_overlap_2d(
        x_intervals,
        z_intervals
    )

    # Anchor the bounding box to the origin.
    min_x = model.new_int_var(
        0, width_limit, "min_x"
    )

    min_z = model.new_int_var(
        0, depth_limit, "min_z"
    )

    model.add_min_equality(
        min_x,
        list(x_vars.values())
    )

    model.add_min_equality(
        min_z,
        list(z_vars.values())
    )

    model.add(min_x == 0)
    model.add(min_z == 0)

    # =========================================
    # CLUSTER BOUNDING BOX
    # =========================================

    cluster_width = model.new_int_var(
        1,
        width_limit,
        "cluster_width"
    )

    cluster_depth = model.new_int_var(
        1,
        depth_limit,
        "cluster_depth"
    )

    model.add_max_equality(
        cluster_width,
        x_ends
    )

    model.add_max_equality(
        cluster_depth,
        z_ends
    )

    cluster_area = model.new_int_var(
        1,
        width_limit * depth_limit,
        "cluster_area"
    )

    model.add_multiplication_equality(
        cluster_area,
        [cluster_width, cluster_depth]
    )

    # =========================================
    # PIN-LEVEL WIRE LENGTH
    # =========================================

    hpwl_terms = []
    direction_terms = []

    offsets = {
        "east":  (1, 0, 0),
        "west":  (-1, 0, 0),
        "north": (0, 0, -1),
        "south": (0, 0, 1),
        "up":    (0, 1, 0),
        "down":  (0, -1, 0)
    }

    def pin_coordinates(pin):

        instance = mapped.cells[pin.owner]

        physical_pin = (
            instance.physical_cell.pins[pin.port]
        )

        px, _, pz = physical_pin.position

        ox, _, oz = offsets[
            physical_pin.facing
        ]

        return (
            x_vars[pin.owner] + px + ox,
            z_vars[pin.owner] + pz + oz
        )

    for index, net in enumerate(
        mapped.logical_netlist.nets.values()
    ):

        if not net.sinks:
            continue

        pins = [
            pin
            for pin in (*net.drivers, *net.sinks)
            if not pin.is_external
            and pin.owner in members
        ]

        if len(pins) < 2:
            continue

        coordinates = [
            pin_coordinates(pin)
            for pin in pins
        ]

        xs = [p[0] for p in coordinates]
        zs = [p[1] for p in coordinates]

        xmin = model.new_int_var(
            -1, width_limit, f"xmin_{index}"
        )

        xmax = model.new_int_var(
            -1, width_limit, f"xmax_{index}"
        )

        zmin = model.new_int_var(
            -1, depth_limit, f"zmin_{index}"
        )

        zmax = model.new_int_var(
            -1, depth_limit, f"zmax_{index}"
        )

        model.add_min_equality(xmin, xs)
        model.add_max_equality(xmax, xs)

        model.add_min_equality(zmin, zs)
        model.add_max_equality(zmax, zs)

        hpwl_terms.append(
            xmax - xmin + zmax - zmin
        )

        # =====================================
        # WESTWARD SIGNAL FLOW PREFERENCE
        # =====================================

        for driver_index, driver in enumerate(
            net.drivers
        ):

            if (
                driver.is_external
                or driver.owner not in members
            ):
                continue

            source_x, _ = pin_coordinates(driver)

            for sink_index, sink in enumerate(
                net.sinks
            ):

                if (
                    sink.is_external
                    or sink.owner not in members
                ):
                    continue

                sink_x, _ = pin_coordinates(sink)

                penalty = model.new_int_var(
                    0,
                    width_limit + 1,
                    f"direction_{index}_"
                    f"{driver_index}_{sink_index}"
                )

                model.add_max_equality(
                    penalty,
                    [0, sink_x - source_x]
                )

                direction_terms.append(penalty)

    # =========================================
    # OPTIMIZATION OBJECTIVE
    # =========================================

    total_hpwl = sum(hpwl_terms)

    total_direction_penalty = sum(
        direction_terms
    )

    model.minimize(
        settings.wirelength_weight * total_hpwl
        + settings.area_weight * cluster_area
        + settings.direction_weight
        * total_direction_penalty
    )

    # =========================================
    # SOLVE
    # =========================================

    solver = cp_model.CpSolver()

    solver.parameters.max_time_in_seconds = (
        settings.solver_timeout
    )

    solver.parameters.num_search_workers = (
        settings.solver_workers
    )

    solver.parameters.random_seed = settings.seed

    status = solver.solve(model)

    if status not in (
        cp_model.OPTIMAL,
        cp_model.FEASIBLE
    ):

        raise RuntimeError(
            f"Cluster {cluster.cluster_id} "
            f"placement failed: "
            f"{solver.status_name(status)}"
        )

    # =========================================
    # EXTRACT LOCAL PLACEMENT
    # =========================================

    origins = {}

    for name in cluster.cells:

        origins[name] = (
            solver.value(x_vars[name]),
            0,
            solver.value(z_vars[name])
        )

    return ClusterPlacement(
        cluster_id=cluster.cluster_id,

        origins=origins,

        dimensions=(
            solver.value(cluster_width),
            max_height,
            solver.value(cluster_depth)
        ),

        hpwl=(
            solver.value(total_hpwl)
            if hpwl_terms else 0
        ),

        objective=solver.objective_value,

        solver_status=solver.status_name(status)
    )