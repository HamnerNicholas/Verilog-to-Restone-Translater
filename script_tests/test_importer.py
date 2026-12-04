from cells.structure_importer import import_structure


def main():

    dimensions, blocks = import_structure(
        "cells/structures/java_26_3/not_01.nbt"
    )

    print(f"Dimensions: {dimensions}")
    print(f"Block count: {len(blocks)}")

    print("\nBLOCKS")

    for block in blocks:
        print(
            f"{block.position}: "
            f"{block.block_type}"
        )

        if block.properties:
            print(f"  {block.properties}")


if __name__ == "__main__":
    main()