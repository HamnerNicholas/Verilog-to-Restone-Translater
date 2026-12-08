from dataclasses import dataclass, field
from math import ceil, sqrt

from ortools.sat.python import cp_model

from cells.cell import Position
from mapping.mapped_netlist import MappedNetlist

from .local_placer import ClusterPlacement
from .settings import ConnectivityPlacementSettings

from placement.placed_netlist import PlacedNetlist

from placement.dependency_graph import (
    build_dependency_graph,
    assign_stages
)

from placement.placer import validate_placement

from cells.rotation import (
    rotate_cell,
    VALID_ROTATIONS
)

@dataclass
class GlobalPlacement:

    cluster_origins: dict[int, Position]

    cell_origins: dict[str, Position]

    dimensions: Position

    hpwl: int

    objective: float

    solver_status: str

    cell_rotations: dict[str, int] = field(
        default_factory=dict
    )


def place_clusters(
    mapped: MappedNetlist,
    local_placements: dict[int, ClusterPlacement],
    settings: ConnectivityPlacementSettings
) -> GlobalPlacement:

    if not local_placements:
        raise ValueError("No clusters to place.")

    spacing = settings.cluster_spacing
    margin = settings.margin

    if spacing < 1 or margin < 1:
        raise ValueError("Invalid placement spacing.")

    model = cp_model.CpModel()

    cluster_lookup = {}

    padded_area = 0
    total_width = 0
    total_depth = 0
    max_height = 0

    for cluster_id, placement in local_placements.items():

        dx, dy, dz = placement.dimensions

        padded_area += (
            (dx + spacing)
            * (dz + spacing)
        )

        total_width += dx + spacing
        total_depth += dz + spacing

        max_height = max(max_height, dy)

        for name in placement.origins:

            if name in cluster_lookup:
                raise ValueError(
                    f"Duplicate cell: {name}"
                )

            cluster_lookup[name] = cluster_id

    if set(cluster_lookup) != set(mapped.cells):
        raise ValueError(
            "Incomplete local placement."
        )

    # =========================================
    # RESOLVE LOCAL CELL ORIENTATIONS
    # =========================================

    rotated_cells = {}
    cell_rotations = {}

    for cluster_id, placement in local_placements.items():

        for name in placement.origins:

            instance = mapped.cells[name]

            rotation = placement.rotations.get(
                name,
                0
            )

            if rotation not in VALID_ROTATIONS:

                raise ValueError(
                    f"Invalid rotation for {name}: "
                    f"{rotation}"
                )

            original = instance.original_cell

            if original is None:

                original = instance.physical_cell

            rotated_cells[name] = rotate_cell(
                original,
                rotation
            )

            cell_rotations[name] = rotation

    side = ceil(sqrt(padded_area)) * 2

    width_limit = max(side, total_width)
    depth_limit = max(side, total_depth)

    x_vars = {}
    z_vars = {}

    x_intervals = []
    z_intervals = []

    x_ends = []
    z_ends = []

    # =========================================
    # CLUSTER POSITION VARIABLES
    # =========================================

    for cluster_id, placement in sorted(
        local_placements.items()
    ):

        dx, _, dz = placement.dimensions

        x = model.new_int_var(
            0,
            width_limit - dx - spacing,
            f"cluster_x_{cluster_id}"
        )

        z = model.new_int_var(
            0,
            depth_limit - dz - spacing,
            f"cluster_z_{cluster_id}"
        )

        x_vars[cluster_id] = x
        z_vars[cluster_id] = z

        x_intervals.append(
            model.new_fixed_size_interval_var(
                x,
                dx + spacing,
                f"cluster_x_interval_{cluster_id}"
            )
        )

        z_intervals.append(
            model.new_fixed_size_interval_var(
                z,
                dz + spacing,
                f"cluster_z_interval_{cluster_id}"
            )
        )

        x_ends.append(x + dx)
        z_ends.append(z + dz)

    model.add_no_overlap_2d(
        x_intervals,
        z_intervals
    )

    # =========================================
    # ANCHOR GLOBAL PLACEMENT
    # =========================================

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
    # GLOBAL BOUNDING BOX
    # =========================================

    width = model.new_int_var(
        1, width_limit, "width"
    )

    depth = model.new_int_var(
        1, depth_limit, "depth"
    )

    model.add_max_equality(
        width,
        x_ends
    )

    model.add_max_equality(
        depth,
        z_ends
    )

    area = model.new_int_var(
        1,
        width_limit * depth_limit,
        "area"
    )

    model.add_multiplication_equality(
        area,
        [width, depth]
    )

    # =========================================
    # GLOBAL PIN COORDINATES
    # =========================================

    offsets = {
        "east":  (1, 0, 0),
        "west":  (-1, 0, 0),
        "north": (0, 0, -1),
        "south": (0, 0, 1),
        "up":    (0, 1, 0),
        "down":  (0, -1, 0)
    }

    def pin_coordinates(pin):

        cluster_id = cluster_lookup[
            pin.owner
        ]

        placement = local_placements[
            cluster_id
        ]

        lx, _, lz = placement.origins[
            pin.owner
        ]

        # Use the orientation selected by
        # the local placement solver.
        physical_cell = rotated_cells[
            pin.owner
        ]

        physical_pin = physical_cell.pins[
            pin.port
        ]

        px, _, pz = physical_pin.position

        ox, _, oz = offsets[
            physical_pin.facing
        ]

        return (

            x_vars[cluster_id]
            + lx
            + px
            + ox,

            z_vars[cluster_id]
            + lz
            + pz
            + oz
        )

    # =========================================
    # INTER-CLUSTER WIRE LENGTH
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
            for pin in (*net.drivers, *net.sinks)
            if not pin.is_external
        ]

        involved_clusters = {
            cluster_lookup[pin.owner]
            for pin in pins
        }

        # Internal nets were already optimized
        # by the local placement solver.
        if len(involved_clusters) < 2:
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

        # Prefer westward signal propagation.
        for di, driver in enumerate(net.drivers):

            if driver.is_external:
                continue

            source_x, _ = pin_coordinates(driver)

            for si, sink in enumerate(net.sinks):

                if sink.is_external:
                    continue

                if (
                    cluster_lookup[driver.owner]
                    == cluster_lookup[sink.owner]
                ):
                    continue

                sink_x, _ = pin_coordinates(sink)

                penalty = model.new_int_var(
                    0,
                    width_limit + 1,
                    f"direction_{index}_{di}_{si}"
                )

                model.add_max_equality(
                    penalty,
                    [0, sink_x - source_x]
                )

                direction_terms.append(penalty)

    # =========================================
    # EXTERNAL I/O WIRE LENGTH ESTIMATION
    # =========================================

    io_terms = []

    for net in mapped.logical_netlist.nets.values():

        if not net.sinks:
            continue

        # External inputs enter from the east.
        for driver in net.drivers:

            if not driver.is_external:
                continue

            for sink in net.sinks:

                if sink.is_external:
                    continue

                sink_x, _ = pin_coordinates(sink)

                io_terms.append(
                    width - sink_x
                )

        # External outputs exit toward the west.
        for sink in net.sinks:

            if not sink.is_external:
                continue

            for driver in net.drivers:

                if driver.is_external:
                    continue

                source_x, _ = pin_coordinates(driver)

                io_terms.append(
                    source_x
                )

    total_io_distance = sum(io_terms)
    # =========================================
    # OPTIMIZATION OBJECTIVE
    # =========================================

    total_hpwl = sum(hpwl_terms)
    total_direction = sum(direction_terms)

    model.minimize(
        settings.global_wirelength_weight
        * total_hpwl

        + settings.global_area_weight
        * area

        + settings.global_direction_weight
        * total_direction

        + settings.global_io_weight
        * total_io_distance
    )

    # =========================================
    # SOLVE
    # =========================================

    solver = cp_model.CpSolver()

    solver.parameters.max_time_in_seconds = (
        settings.global_solver_timeout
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
            "Global placement failed: "
            f"{solver.status_name(status)}"
        )

    # =========================================
    # EXTRACT GLOBAL COORDINATES
    # =========================================

    cluster_origins = {}
    cell_origins = {}

    for cluster_id, placement in (
        local_placements.items()
    ):

        gx = solver.value(
            x_vars[cluster_id]
        ) + margin

        gz = solver.value(
            z_vars[cluster_id]
        ) + margin

        cluster_origins[cluster_id] = (
            gx, 0, gz
        )

        for name, origin in placement.origins.items():

            lx, ly, lz = origin

            cell_origins[name] = (
                gx + lx,
                ly,
                gz + lz
            )

    return GlobalPlacement(

        cluster_origins=cluster_origins,

        cell_origins=cell_origins,

        cell_rotations=cell_rotations,

        dimensions=(
            solver.value(width) + 2 * margin,
            max_height,
            solver.value(depth) + 2 * margin
        ),

        hpwl=(
            solver.value(total_hpwl)
            if hpwl_terms else 0
        ),

        objective=solver.objective_value,

        solver_status=solver.status_name(status)
    )

def finalize_placement(
    mapped: MappedNetlist,
    result: GlobalPlacement
) -> PlacedNetlist:

    if set(result.cell_origins) != set(mapped.cells):

        raise ValueError(
            "Global placement contains "
            "incorrect cell membership."
        )

    if result.cell_rotations:

        if set(result.cell_rotations) != set(mapped.cells):

            raise ValueError(
                "Global placement contains "
                "incorrect rotation membership."
            )

    # =========================================
    # APPLY FINAL CELL PLACEMENT
    # =========================================

    for name, origin in result.cell_origins.items():

        instance = mapped.cells[name]

        rotation = result.cell_rotations.get(
            name,
            0
        )

        # Always rotate from the original
        # standard cell definition.
        instance.set_rotation(rotation)

        instance.origin = origin

    # =========================================
    # BUILD LOGICAL STAGES
    # =========================================

    graph = build_dependency_graph(mapped)

    stages = assign_stages(graph)

    placed = PlacedNetlist(
        mapped_netlist=mapped,
        stages=stages,
        dimensions=result.dimensions
    )

    # =========================================
    # VALIDATE PHYSICAL PLACEMENT
    # =========================================

    errors = validate_placement(placed)

    if errors:

        raise RuntimeError(
            "\n".join(errors)
        )

    print("\nCELL ORIENTATIONS")
    print("=" * 50)

    for name, instance in mapped.cells.items():

        print(
            f"{instance.physical_cell.name}: "
            f"rotation={instance.rotation}, "
            f"origin={instance.origin}"
        )

    return placed

def print_rotation_summary(
    result: GlobalPlacement
):

    counts = {
        rotation: 0
        for rotation in VALID_ROTATIONS
    }

    for rotation in result.cell_rotations.values():

        counts[rotation] += 1

    total = sum(counts.values())

    print("\nCELL ROTATION SUMMARY")
    print("=" * 50)

    for rotation, count in counts.items():

        percentage = (
            100 * count / total
            if total else 0
        )

        print(
            f"{rotation:3d} degrees: "
            f"{count:3d} cells "
            f"({percentage:.1f}%)"
        )

    print(f"Total cells: {total}")

    print(
        f"Rotated cells: "
        f"{total - counts[0]}"
    )