from cells.cell import Position


HORIZONTAL_OFFSETS = (
    (1, 0, 0),
    (-1, 0, 0),
    (0, 0, 1),
    (0, 0, -1)
)


def neighbors_3d(
    position: Position
) -> list[Position]:

    x, y, z = position

    neighbors = []

    for dx, _, dz in HORIZONTAL_OFFSETS:

        for dy in (0, 1, -1):

            neighbors.append((
                x + dx,
                y + dy,
                z + dz
            ))

    return neighbors


def support_position(
    position: Position
) -> Position:

    x, y, z = position

    return (x, y - 1, z)


def headroom_position(
    position: Position
) -> Position:

    x, y, z = position

    return (x, y + 1, z)


def is_valid_transition(
    current: Position,
    following: Position
) -> bool:

    dx = abs(following[0] - current[0])
    dy = abs(following[1] - current[1])
    dz = abs(following[2] - current[2])

    return (
        dx + dz == 1
        and dy <= 1
    )


def is_vertical_transition(
    current: Position,
    following: Position
) -> bool:

    return current[1] != following[1]