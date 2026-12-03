import argparse
import time

from pathlib import Path

from synthesis.yosys_interface import synthesize

from synthesis.netlist_parser import (
    parse_netlist,
    validate_netlist
)

from cells.library import CellLibrary

from mapping.technology_mapper import map_netlist

from placement.placer import (
    PlacementSettings,
    place_netlist,
    validate_placement
)

from physical.assembler import assemble_layout

from export.structure_exporter import export_structure


def compile_circuit(
    input_file,
    top_module,
    output_file
):

    start = time.perf_counter()

    print("\n[1/6] SYNTHESIS")

    json_file = synthesize(
        input_file=input_file,
        top_module=top_module,
        output_file=f"build/{top_module}.json"
    )

    print("\n[2/6] NETLIST PARSING")

    netlist = parse_netlist(
        json_file,
        top_module
    )

    errors = validate_netlist(netlist)

    if errors:
        raise ValueError("\n".join(errors))

    print(f"Ports: {len(netlist.ports)}")
    print(f"Cells: {len(netlist.cells)}")
    print(f"Nets:  {len(netlist.nets)}")

    print("\n[3/6] TECHNOLOGY MAPPING")

    library = CellLibrary()

    library.load(
        "cells/definitions/java_26_3"
    )

    mapped = map_netlist(
        netlist,
        library
    )

    print(f"Mapped cells: {len(mapped.cells)}")

    print("\n[4/6] PHYSICAL PLACEMENT")

    placed = place_netlist(
        mapped,
        PlacementSettings(
            channel_width=4,
            cell_spacing=3,
            margin=4
        )
    )

    errors = validate_placement(placed)

    if errors:
        raise ValueError("\n".join(errors))

    print(f"Stages: {max(placed.stages.values())}")
    print(f"Dimensions: {placed.dimensions}")

    print("\n[5/6] PHYSICAL ASSEMBLY")

    layout = assemble_layout(placed)

    print(f"Physical blocks: {len(layout.blocks)}")

    print("\n[6/6] STRUCTURE EXPORT")

    export_structure(
        layout=layout,
        filename=output_file,
        reference_structure=(
            "cells/structures/java_26_3/not_01.nbt"
        )
    )

    elapsed = time.perf_counter() - start

    print("\nCOMPILATION SUMMARY")
    print(f"Module: {top_module}")
    print(f"Cells: {len(mapped.cells)}")
    print(f"Nets: {len(netlist.nets)}")
    print(f"Dimensions: {layout.dimensions}")
    print(f"Blocks: {len(layout.blocks)}")
    print(f"Compilation time: {elapsed:.3f} seconds")
    print(f"Output: {output_file}")


def main():

    parser = argparse.ArgumentParser(
        description="Verilog to Minecraft Redstone Compiler"
    )

    parser.add_argument(
        "input",
        help="Input Verilog file"
    )

    parser.add_argument(
        "--top",
        required=True,
        help="Top-level Verilog module"
    )

    parser.add_argument(
        "--output",
        default=None,
        help="Output NBT structure"
    )

    args = parser.parse_args()

    output_file = (
        args.output
        or f"build/{args.top}_placed.nbt"
    )

    compile_circuit(
        args.input,
        args.top,
        output_file
    )


if __name__ == "__main__":
    main()