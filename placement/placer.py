from dataclasses import dataclass

from mapping.mapped_netlist import MappedNetlist

from .placed_netlist import PlacedNetlist

from .dependency_graph import (
    build_dependency_graph,
    assign_stages,
    group_by_stage
)


@dataclass
class PlacementSettings:

    channel_width: int = 4
    cell_spacing: int = 3
    margin: int = 4

def validate_stage_order(
    original: dict[int, list[str]],
    candidate: dict[int, list[str]]
):

    if set(original) != set(candidate):

        raise ValueError(
            "Candidate contains incorrect stages."
        )

    for stage, names in original.items():

        proposed = candidate[stage]

        if len(proposed) != len(names):

            raise ValueError(
                f"Incorrect cell count in stage {stage}"
            )

        if set(proposed) != set(names):

            raise ValueError(
                f"Incorrect cells in stage {stage}"
            )

def place_netlist(
    mapped: MappedNetlist,
    settings: PlacementSettings | None = None,
    stage_order: dict[int, list[str]] | None = None
) -> PlacedNetlist:

    if settings is None:
        settings = PlacementSettings()

    if min(
        settings.channel_width,
        settings.cell_spacing,
        settings.margin
    ) < 1:
        raise ValueError(
            "Placement spacing must be positive."
        )

    if not mapped.cells:
        raise ValueError("No cells to place.")

    # Determine logical stages.
    graph = build_dependency_graph(mapped)

    stages = assign_stages(graph)

    groups = group_by_stage(stages)

    # Apply custom stage ordering if provided.
    if stage_order is not None:

        validate_stage_order(
            groups,
            stage_order
        )

        groups = {
            stage: names.copy()
            for stage, names in stage_order.items()
        }

    # Begin at the western boundary.
    x_cursor = settings.margin

    max_x = 0
    max_y = 0
    max_z = 0

    # Place final stages first, since our
    # signal travels toward negative X.
    for stage in sorted(groups, reverse=True):

        names = groups[stage]

        # Determine the widest cell in this stage.
        stage_width = max(
            mapped.cells[name]
            .physical_cell.dimensions[0]
            for name in names
        )

        z_cursor = settings.margin

        for name in names:

            instance = mapped.cells[name]

            dx, dy, dz = (
                instance.physical_cell.dimensions
            )

            # Assign the cell origin.
            instance.origin = (
                x_cursor,
                0,
                z_cursor
            )

            # Update the overall circuit bounds.
            max_x = max(
                max_x,
                x_cursor + dx
            )

            max_y = max(
                max_y,
                dy
            )

            max_z = max(
                max_z,
                z_cursor + dz
            )

            # Advance to the next cell in Z.
            z_cursor += (
                dz + settings.cell_spacing
            )

        # Advance to the next stage in X.
        x_cursor += (
            stage_width + settings.channel_width
        )

    dimensions = (
        max_x + settings.margin,
        max_y,
        max_z + settings.margin
    )

    return PlacedNetlist(
        mapped_netlist=mapped,
        stages=stages,
        dimensions=dimensions
    )

def validate_placement(
    placed: PlacedNetlist
) -> list[str]:

    errors = []

    occupied = {}

    width, height, depth = placed.dimensions

    for name, instance in (
        placed.mapped_netlist.cells.items()
    ):

        if instance.origin is None:

            errors.append(
                f"Cell {name} is unplaced."
            )

            continue

        ox, oy, oz = instance.origin

        dx, dy, dz = (
            instance.physical_cell.dimensions
        )

        for x in range(ox, ox + dx):
            for y in range(oy, oy + dy):
                for z in range(oz, oz + dz):

                    position = (x, y, z)

                    # Check circuit boundaries.
                    if not (
                        0 <= x < width
                        and 0 <= y < height
                        and 0 <= z < depth
                    ):

                        errors.append(
                            f"{name} is out of bounds "
                            f"at {position}."
                        )

                    # Check cell overlap.
                    if position in occupied:

                        errors.append(
                            f"Overlap at {position}: "
                            f"{name} and "
                            f"{occupied[position]}"
                        )

                    else:

                        occupied[position] = name

    return errors