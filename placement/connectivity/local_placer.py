from dataclasses import dataclass, field

from math import ceil, sqrt

from ortools.sat.python import cp_model

from cells.cell import Position

from cells.rotation import (
    rotate_cell,
    VALID_ROTATIONS
)

from mapping.mapped_netlist import MappedNetlist

from .clustering import CellCluster
from .settings import ConnectivityPlacementSettings


@dataclass
class ClusterPlacement:

    cluster_id: int

    origins: dict[str, Position]

    dimensions: Position

    hpwl: int

    objective: float

    solver_status: str

    rotations: dict[str, int] = field(
        default_factory=dict
    )


OFFSETS = {
    "east":  (1, 0, 0),
    "west":  (-1, 0, 0),
    "north": (0, 0, -1),
    "south": (0, 0, 1),
    "up":    (0, 1, 0),
    "down":  (0, -1, 0)
}


def place_cluster(
    mapped: MappedNetlist,
    cluster: CellCluster,
    settings: ConnectivityPlacementSettings
) -> ClusterPlacement:

    if not cluster.cells:

        raise ValueError(
            "Cannot place empty cluster."
        )

    spacing = settings.cell_spacing

    if spacing < 1:

        raise ValueError(
            "Cell spacing must be positive."
        )

    model = cp_model.CpModel()

    members = set(cluster.cells)

    # =========================================
    # ALLOWED CELL ROTATIONS
    # =========================================

    allowed_rotations = (
        settings.allowed_rotations
        if settings.rotate_cells
        else (0,)
    )

    if not allowed_rotations:

        raise ValueError(
            "No allowed cell rotations."
        )

    if any(
        rotation not in VALID_ROTATIONS
        for rotation in allowed_rotations
    ):

        raise ValueError(
            "Invalid allowed cell rotation."
        )

    # =========================================
    # PRECOMPUTE CELL ORIENTATIONS
    # =========================================

    variants = {}

    for name in cluster.cells:

        instance = mapped.cells[name]

        original = instance.original_cell

        if original is None:

            original = instance.physical_cell

        variants[name] = [

            rotate_cell(
                original,
                rotation
            )

            for rotation in allowed_rotations
        ]

    # =========================================
    # PLACEMENT BOUNDARY
    # =========================================

    padded_area = 0

    total_width = 0
    total_depth = 0

    for name in cluster.cells:

        orientations = variants[name]

        max_width = max(
            cell.dimensions[0]
            for cell in orientations
        )

        max_depth = max(
            cell.dimensions[2]
            for cell in orientations
        )

        padded_area += max(
            (cell.dimensions[0] + spacing)
            * (cell.dimensions[2] + spacing)
            for cell in orientations
        )

        total_width += max_width + spacing

        total_depth += max_depth + spacing

    side = ceil(sqrt(padded_area)) * 2

    width_limit = max(
        side,
        total_width
    )

    depth_limit = max(
        side,
        total_depth
    )

    # =========================================
    # SOLVER VARIABLES
    # =========================================

    x_vars = {}
    z_vars = {}

    rotation_vars = {}

    width_vars = {}
    depth_vars = {}

    x_intervals = []
    z_intervals = []

    x_ends = []
    z_ends = []

    max_height = 0

    # =========================================
    # CELL POSITION AND ORIENTATION
    # =========================================

    for index, name in enumerate(
        cluster.cells
    ):

        orientations = variants[name]

        widths = [
            cell.dimensions[0]
            for cell in orientations
        ]

        depths = [
            cell.dimensions[2]
            for cell in orientations
        ]

        heights = [
            cell.dimensions[1]
            for cell in orientations
        ]

        rotation = model.new_int_var(
            0,
            len(allowed_rotations) - 1,
            f"rotation_{index}"
        )

        rotation_vars[name] = rotation

        width = model.new_int_var(
            min(widths),
            max(widths),
            f"width_{index}"
        )

        depth = model.new_int_var(
            min(depths),
            max(depths),
            f"depth_{index}"
        )

        model.add_element(
            rotation,
            widths,
            width
        )

        model.add_element(
            rotation,
            depths,
            depth
        )

        width_vars[name] = width
        depth_vars[name] = depth

        # Position variables.
        x = model.new_int_var(
            0,
            width_limit - min(widths) - spacing,
            f"x_{index}"
        )

        z = model.new_int_var(
            0,
            depth_limit - min(depths) - spacing,
            f"z_{index}"
        )

        x_vars[name] = x
        z_vars[name] = z

        # Physical footprint boundaries.
        x_end = model.new_int_var(
            1,
            width_limit,
            f"x_end_{index}"
        )

        z_end = model.new_int_var(
            1,
            depth_limit,
            f"z_end_{index}"
        )

        model.add(
            x_end == x + width
        )

        model.add(
            z_end == z + depth
        )

        x_ends.append(x_end)
        z_ends.append(z_end)

        # Padded footprint boundaries.
        padded_x_end = model.new_int_var(
            1,
            width_limit,
            f"padded_x_end_{index}"
        )

        padded_z_end = model.new_int_var(
            1,
            depth_limit,
            f"padded_z_end_{index}"
        )

        model.add(
            padded_x_end == x_end + spacing
        )

        model.add(
            padded_z_end == z_end + spacing
        )

        # Variable-sized placement intervals.
        x_intervals.append(
            model.new_interval_var(
                x,
                width + spacing,
                padded_x_end,
                f"x_interval_{index}"
            )
        )

        z_intervals.append(
            model.new_interval_var(
                z,
                depth + spacing,
                padded_z_end,
                f"z_interval_{index}"
            )
        )

        max_height = max(
            max_height,
            max(heights)
        )

    # =========================================
    # NON-OVERLAP CONSTRAINT
    # =========================================

    model.add_no_overlap_2d(
        x_intervals,
        z_intervals
    )

    # Anchor bounding box to the origin.
    min_x = model.new_int_var(
        0,
        width_limit,
        "min_x"
    )

    min_z = model.new_int_var(
        0,
        depth_limit,
        "min_z"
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
    # ROTATION-AWARE PIN COORDINATES
    # =========================================

    pin_cache = {}

    def pin_coordinates(pin):

        key = (
            pin.owner,
            pin.port
        )

        # Reuse existing pin variables.
        if key in pin_cache:

            return pin_cache[key]

        orientations = variants[
            pin.owner
        ]

        x_offsets = []
        z_offsets = []

        for cell in orientations:

            physical_pin = cell.pins[
                pin.port
            ]

            px, _, pz = (
                physical_pin.position
            )

            ox, _, oz = OFFSETS[
                physical_pin.facing
            ]

            x_offsets.append(px + ox)
            z_offsets.append(pz + oz)

        rotation = rotation_vars[
            pin.owner
        ]

        pin_index = len(pin_cache)

        pin_offset_x = model.new_int_var(
            min(x_offsets),
            max(x_offsets),
            f"pin_offset_x_{pin_index}"
        )

        pin_offset_z = model.new_int_var(
            min(z_offsets),
            max(z_offsets),
            f"pin_offset_z_{pin_index}"
        )

        model.add_element(
            rotation,
            x_offsets,
            pin_offset_x
        )

        model.add_element(
            rotation,
            z_offsets,
            pin_offset_z
        )

        coordinates = (

            x_vars[pin.owner]
            + pin_offset_x,

            z_vars[pin.owner]
            + pin_offset_z
        )

        pin_cache[key] = coordinates

        return coordinates

    # =========================================
    # PIN-LEVEL WIRE LENGTH
    # =========================================

    hpwl_terms = []
    direction_terms = []

    for index, net in enumerate(
        mapped.logical_netlist.nets.values()
    ):

        if not net.sinks:
            continue

        pins = [

            pin

            for pin in (
                *net.drivers,
                *net.sinks
            )

            if not pin.is_external
            and pin.owner in members
        ]

        if len(pins) < 2:
            continue

        coordinates = [

            pin_coordinates(pin)

            for pin in pins
        ]

        xs = [
            p[0]
            for p in coordinates
        ]

        zs = [
            p[1]
            for p in coordinates
        ]

        xmin = model.new_int_var(
            -1,
            width_limit,
            f"xmin_{index}"
        )

        xmax = model.new_int_var(
            -1,
            width_limit,
            f"xmax_{index}"
        )

        zmin = model.new_int_var(
            -1,
            depth_limit,
            f"zmin_{index}"
        )

        zmax = model.new_int_var(
            -1,
            depth_limit,
            f"zmax_{index}"
        )

        model.add_min_equality(
            xmin,
            xs
        )

        model.add_max_equality(
            xmax,
            xs
        )

        model.add_min_equality(
            zmin,
            zs
        )

        model.add_max_equality(
            zmax,
            zs
        )

        hpwl_terms.append(
            xmax - xmin
            + zmax - zmin
        )

        # =====================================
        # WESTWARD SIGNAL FLOW PREFERENCE
        # =====================================

        # Retain the original preference only
        # when cell rotation is disabled.
        if settings.rotate_cells:
            continue

        for driver_index, driver in enumerate(
            net.drivers
        ):

            if (
                driver.is_external
                or driver.owner not in members
            ):
                continue

            source_x, _ = pin_coordinates(
                driver
            )

            for sink_index, sink in enumerate(
                net.sinks
            ):

                if (
                    sink.is_external
                    or sink.owner not in members
                ):
                    continue

                sink_x, _ = pin_coordinates(
                    sink
                )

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

                direction_terms.append(
                    penalty
                )

    # =========================================
    # OPTIMIZATION OBJECTIVE
    # =========================================

    total_hpwl = sum(hpwl_terms)

    total_direction_penalty = sum(
        direction_terms
    )

    model.minimize(

        settings.wirelength_weight
        * total_hpwl

        + settings.area_weight
        * cluster_area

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

    solver.parameters.random_seed = (
        settings.seed
    )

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
    rotations = {}

    for name in cluster.cells:

        origins[name] = (

            solver.value(
                x_vars[name]
            ),

            0,

            solver.value(
                z_vars[name]
            )
        )

        rotation_index = solver.value(
            rotation_vars[name]
        )

        rotations[name] = allowed_rotations[
            rotation_index
        ]

    return ClusterPlacement(

        cluster_id=cluster.cluster_id,

        origins=origins,

        rotations=rotations,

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

        solver_status=solver.status_name(
            status
        )
    )