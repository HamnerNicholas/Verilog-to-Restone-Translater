from routing.three_d.geometry import (
    neighbors_3d,
    support_position,
    headroom_position,
    is_valid_transition
)


def main():

    origin = (5, 4, 5)

    neighbors = neighbors_3d(origin)

    print("3D GEOMETRY TEST")
    print(f"Origin: {origin}")
    print(f"Neighbors: {len(neighbors)}")

    for position in neighbors:

        print(position)

        assert is_valid_transition(
            origin,
            position
        )

    assert len(neighbors) == 12
    assert len(set(neighbors)) == 12

    assert support_position(origin) == (5, 3, 5)

    assert headroom_position(origin) == (5, 5, 5)

    # Pure vertical movement must be illegal.
    assert not is_valid_transition(
        origin,
        (5, 5, 5)
    )

    # Horizontal diagonal movement is illegal.
    assert not is_valid_transition(
        origin,
        (6, 4, 6)
    )

    # Staircase movement is legal.
    assert is_valid_transition(
        origin,
        (6, 5, 5)
    )

    print("\n3D geometry validation passed.")


if __name__ == "__main__":
    main()