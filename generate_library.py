from pathlib import Path

from cells.cell_generator import generate_cell


VERSION = "java_26_3"

STRUCTURES = Path("cells/structures") / VERSION
METADATA = Path("cells/metadata") / VERSION
DEFINITIONS = Path("cells/definitions") / VERSION


def main():

    generated = 0
    failed = 0

    metadata_files = sorted(METADATA.glob("*.json"))

    if not metadata_files:
        raise RuntimeError("No cell metadata files found.")

    for metadata_file in metadata_files:

        cell_name = metadata_file.stem

        structure_file = STRUCTURES / f"{cell_name}.nbt"
        output_file = DEFINITIONS / f"{cell_name}.json"

        print(f"\nProcessing {cell_name}...")

        try:

            generate_cell(
                structure_file=structure_file,
                metadata_file=metadata_file,
                output_file=output_file
            )

            generated += 1

        except Exception as error:

            print(f"ERROR: {error}")
            failed += 1

    print("\nLIBRARY GENERATION SUMMARY")
    print(f"Generated: {generated}")
    print(f"Failed:    {failed}")

    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()