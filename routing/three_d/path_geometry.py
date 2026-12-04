from cells.cell import Position

from .geometry import (
    support_position,
    headroom_position
)

from .rules import electrical_neighbors


def can_extend_path(
    path: list[Position],
    following: Position,
    geometry: PathGeometry | None = None
) -> bool:

    if geometry is None:
        geometry = build_path_geometry(path)

    wires = geometry.wires
    supports = geometry.supports
    headroom = geometry.headroom

    new_support = support_position(following)
    new_headroom = headroom_position(following)

    if following in wires:
        return False

    if following in supports:
        return False

    if following in headroom:
        return False

    if new_support in wires:
        return False

    if new_support in headroom:
        return False

    if new_headroom in wires:
        return False

    if new_headroom in supports:
        return False

    for neighbor in electrical_neighbors(following):

        if neighbor in geometry.earlier_wires:
            return False

    return True

from dataclasses import dataclass


@dataclass
class PathGeometry:

    wires: set[Position]
    supports: set[Position]
    headroom: set[Position]
    earlier_wires: set[Position]


def build_path_geometry(
    path: list[Position]
) -> PathGeometry:

    return PathGeometry(

        wires=set(path),

        supports={
            support_position(p)
            for p in path
        },

        headroom={
            headroom_position(p)
            for p in path
        },

        earlier_wires=set(path[:-1])
    )