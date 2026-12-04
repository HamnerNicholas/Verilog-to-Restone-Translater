from routing.three_d.path_geometry import (
    can_extend_path
)


def main():

    print("3D PATH GEOMETRY TEST")

    # Valid horizontal extension.
    path = [
        (5, 1, 5),
        (6, 1, 5)
    ]

    assert can_extend_path(
        path,
        (7, 1, 5)
    )

    print("Horizontal extension: PASS")

    # Valid staircase.
    path = [
        (5, 1, 5),
        (6, 2, 5),
        (7, 3, 5)
    ]

    assert can_extend_path(
        path,
        (8, 4, 5)
    )

    print("Ascending staircase: PASS")

    # Foundation obstructs earlier headroom.
    assert not can_extend_path(
        path,
        (6, 4, 5)
    )

    print("Foundation/headroom collision: PASS")

    # Repeated wire position.
    assert not can_extend_path(
        path,
        (6, 2, 5)
    )

    print("Repeated position rejection: PASS")

    # Unintended connection to earlier dust.
    path = [
        (5, 1, 5),
        (6, 1, 5),
        (6, 1, 6)
    ]

    assert not can_extend_path(
        path,
        (5, 1, 6)
    )

    print("Unintended connection rejection: PASS")

    print("\nPath geometry validation passed.")


if __name__ == "__main__":
    main()