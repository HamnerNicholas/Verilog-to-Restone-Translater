from cells.cell import Position


MAX_DUST_LENGTH = 15


def is_straight(
    path: list[Position],
    index: int
) -> bool:

    if index <= 0 or index >= len(path) - 1:
        return False

    previous = path[index - 1]
    current = path[index]
    following = path[index + 1]

    incoming = tuple(
        current[i] - previous[i]
        for i in range(3)
    )

    outgoing = tuple(
        following[i] - current[i]
        for i in range(3)
    )

    return (
        incoming == outgoing
        and incoming[1] == 0
        and abs(incoming[0]) + abs(incoming[2]) == 1
    )


def plan_repeaters(
    path: list[Position],
    initial_strength: int = 15,
    forbidden: set[int] | None = None
) -> set[int]:

    if not path:
        raise ValueError("Empty routing path.")

    if not 1 <= initial_strength <= 15:
        raise ValueError("Invalid initial signal strength.")

    forbidden = forbidden or set()

    repeaters = set()

    segment_start = 0
    available_strength = initial_strength

    while (
        len(path) - segment_start
        > available_strength
    ):

        latest = min(
            segment_start + available_strength,
            len(path) - 2
        )

        selected = None

        for index in range(
            latest,
            segment_start - 1,
            -1
        ):

            if index in forbidden:
                continue

            if is_straight(path, index):

                selected = index
                break

        if selected is None:

            raise ValueError(
                "No legal repeater position "
                "before signal expiration."
            )

        repeaters.add(selected)

        segment_start = selected + 1
        available_strength = 15

    return repeaters

def repeater_facing(
    previous: Position,
    current: Position
) -> str:

    direction = tuple(
        current[i] - previous[i]
        for i in range(3)
    )

    facing = {
        (1, 0, 0): "west",
        (-1, 0, 0): "east",
        (0, 0, 1): "north",
        (0, 0, -1): "south"
    }

    if direction not in facing:

        raise ValueError(
            f"Invalid repeater direction: {direction}"
        )

    return facing[direction]

def calculate_signal_strengths(
    path: list[Position],
    repeaters: set[int],
    initial_strength: int = 15
) -> dict[Position, int]:

    strengths = {}

    strength = initial_strength

    for index, position in enumerate(path):

        if index in repeaters:

            if strength < 0:
                raise ValueError(
                    "Repeater cannot receive a signal."
                )

            strength = 15

            strengths[position] = strength

        else:

            if strength <= 0:
                raise ValueError(
                    f"Signal expired at {position}"
                )

            strengths[position] = strength

            strength -= 1

    return strengths