from dataclasses import dataclass

from ortools.sat.python import cp_model

from placement.placed_netlist import PlacedNetlist


TerminalKey = tuple[str, int]


@dataclass
class IOPlacement:

    input_positions: dict[TerminalKey, int]

    output_positions: dict[TerminalKey, int]

    input_cost: int

    output_cost: int

    depth: int


def collect_terminal_targets(
    placed: PlacedNetlist
) -> tuple[
    dict[TerminalKey, list[int]],
    dict[TerminalKey, list[int]]
]:

    netlist = (
        placed.mapped_netlist.logical_netlist
    )

    inputs = {}
    outputs = {}

    # Register every external port bit,
    # including unused terminals.
    for port in netlist.ports.values():

        for index, net_id in enumerate(port.bits):

            key = (port.name, index)

            if port.direction == "input":

                inputs[key] = []

            elif port.direction == "output":

                outputs[key] = []

            else:

                raise ValueError(
                    f"Unsupported port: {port.name}"
                )

    # Extract physical pin access coordinates.
    for net in netlist.nets.values():

        # External drivers are input terminals.
        for driver in net.drivers:

            if not driver.is_external:
                continue

            key = (
                driver.port,
                driver.bit_index
            )

            for sink in net.sinks:

                if sink.is_external:
                    continue

                _, _, z = (
                    placed.get_pin_access_position(
                        sink.owner,
                        sink.port
                    )
                )

                inputs[key].append(z)

        # External sinks are output terminals.
        for sink in net.sinks:

            if not sink.is_external:
                continue

            key = (
                sink.port,
                sink.bit_index
            )

            for driver in net.drivers:

                if driver.is_external:
                    continue

                _, _, z = (
                    placed.get_pin_access_position(
                        driver.owner,
                        driver.port
                    )
                )

                outputs[key].append(z)

    return inputs, outputs


def preferred_position(
    targets: list[int],
    fallback: int
) -> float:

    if not targets:
        return float(fallback)

    return sum(targets) / len(targets)


def solve_terminal_positions(
    targets: dict[TerminalKey, list[int]],
    depth: int,
    spacing: int,
    margin: int = 2,
    timeout: float = 5.0
) -> tuple[dict[TerminalKey, int], int]:

    if not targets:
        return {}, 0

    if spacing < 3:
        raise ValueError(
            "I/O spacing must be at least 3."
        )

    lower = margin
    upper = depth - margin - 1

    required_span = (
        (len(targets) - 1) * spacing
    )

    if upper - lower < required_span:

        raise ValueError(
            "Insufficient depth for I/O placement."
        )

    # Establish a connectivity-driven ordering.
    ordered = sorted(
        targets,
        key=lambda key: (
            preferred_position(
                targets[key],
                depth // 2
            ),
            key
        )
    )

    model = cp_model.CpModel()

    positions = {}
    distance_terms = []

    for index, key in enumerate(ordered):

        z = model.new_int_var(
            lower,
            upper,
            f"terminal_{index}"
        )

        positions[key] = z

        # Enforce spacing between terminals.
        if index > 0:

            previous = positions[
                ordered[index - 1]
            ]

            model.add(
                z >= previous + spacing
            )

        # Minimize distance to connected pins.
        pin_targets = targets[key]

        for target_index, target in enumerate(
            pin_targets
        ):

            distance = model.new_int_var(
                0,
                max(
                    abs(lower - target),
                    abs(upper - target)
                ),
                f"distance_{index}_{target_index}"
            )

            model.add_abs_equality(
                distance,
                z - target
            )

            distance_terms.append(distance)

    model.minimize(
        sum(distance_terms)
    )

    solver = cp_model.CpSolver()

    solver.parameters.max_time_in_seconds = (
        timeout
    )

    solver.parameters.num_search_workers = 1
    solver.parameters.random_seed = 42

    status = solver.solve(model)

    if status not in (
        cp_model.OPTIMAL,
        cp_model.FEASIBLE
    ):

        raise RuntimeError(
            "Adaptive I/O placement failed: "
            f"{solver.status_name(status)}"
        )

    result = {
        key: solver.value(z)
        for key, z in positions.items()
    }

    cost = sum(
        abs(result[key] - target)
        for key, pin_targets in targets.items()
        for target in pin_targets
    )

    return result, cost


def optimize_io_placement(
    placed: PlacedNetlist,
    spacing: int = 5,
    margin: int = 2
) -> IOPlacement:

    if spacing < 3:
        raise ValueError(
            "I/O spacing must be at least 3."
        )

    if margin < 0:
        raise ValueError(
            "I/O margin cannot be negative."
        )

    inputs, outputs = (
        collect_terminal_targets(placed)
    )

    _, _, depth = placed.dimensions

    terminal_count = max(
        len(inputs),
        len(outputs)
    )

    required_depth = (
        max(0, terminal_count - 1) * spacing
        + 2 * margin
        + 1
    )

    depth = max(
        depth,
        required_depth
    )

    input_positions, input_cost = (
        solve_terminal_positions(
            inputs,
            depth,
            spacing,
            margin
        )
    )

    output_positions, output_cost = (
        solve_terminal_positions(
            outputs,
            depth,
            spacing,
            margin
        )
    )

    return IOPlacement(
        input_positions=input_positions,
        output_positions=output_positions,
        input_cost=input_cost,
        output_cost=output_cost,
        depth=depth
    )