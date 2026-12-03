from cells.library import CellLibrary


def main():

    library = CellLibrary()

    library.load(
        "cells/definitions/java_26_3"
    )

    print(f"Loaded cells: {len(library.cells)}")

    for cell in library.cells.values():

        max_delay = max(
            (
                arc.delay_ticks
                for arc in cell.timing
            ),
            default=0
        )

        print(f"\n{cell.name}")
        print(f"  Primitive:  {cell.cell_type}")
        print(f"  Dimensions: {cell.dimensions}")
        print(f"  Blocks:     {len(cell.blocks)}")
        print(f"  Delay:      {max_delay} RT")

        print("  Pins:")

        for pin in cell.pins.values():

            print(
                f"    {pin.name}: "
                f"{pin.position}, "
                f"{pin.direction}, "
                f"{pin.facing}"
            )


if __name__ == "__main__":
    main()