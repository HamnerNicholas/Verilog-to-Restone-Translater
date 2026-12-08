import argparse
import time

from pathlib import Path
from copy import deepcopy

from synthesis.yosys_interface import synthesize

from synthesis.netlist_parser import (
    parse_netlist,
    validate_netlist
)

from cells.library import CellLibrary

from mapping.technology_mapper import map_netlist

from placement.placer import (
    place_netlist,
    validate_placement
)

from placement.connectivity.io_placer import (
    optimize_io_placement
)

from placement.connectivity.placer import (
    place_netlist_connectivity
)

from placement.cache import (
    load_placement,
    save_placement
)

from physical.assembler import assemble_layout
from physical.io_placer import place_io
from physical.io_labels import add_io_labels

from export.structure_exporter import export_structure

from routing.global_router import route_all_nets

from routing.three_d.volume import expand_routing_volume

from routing.three_d.escape_channels import (
    reserve_escape_channels
)

from routing.three_d.validation import (
    validate_routing_3d
)

from routing.validation import validate_routing

from routing.iterative_router import iterative_route

from routing.endpoints import build_routing_nets
from routing.routing_grid import build_routing_grid

from compiler_settings import CompilerSettings


def route_circuit(
    placed,
    layout,
    settings: CompilerSettings
):

    print("\nACTIVE 3D ROUTING SETTINGS")
    print("=" * 50)

    print(f"Height: {settings.routing.height}")
    print(f"Horizontal cost: {settings.routing.horizontal_cost}")
    print(f"Vertical cost: {settings.routing.vertical_cost}")
    print(f"Vertical clearance: {settings.routing.vertical_clearance}")
    print(f"Heuristic weight: {settings.routing.heuristic_weight}")
    print(f"Search budget: {settings.routing.max_search_expansions}")
    print(f"Branch candidates: {settings.routing.max_branch_candidates}")

    if settings.adaptive_io:

        io_result = optimize_io_placement(
            placed,
            spacing=settings.io_spacing
        )

        width, height, depth = layout.dimensions

        layout.dimensions = (
            width,
            height,
            max(depth, io_result.depth)
        )

        external_endpoints = place_io(
            placed,
            layout,
            spacing=settings.io_spacing,
            input_clearance=settings.input_clearance,
            input_positions=io_result.input_positions,
            output_positions=io_result.output_positions
        )

        print("I/O placement: adaptive")

        print(
            f"Input Z-distance: "
            f"{io_result.input_cost}"
        )

        print(
            f"Output Z-distance: "
            f"{io_result.output_cost}"
        )

    else:

        external_endpoints = place_io(
            placed,
            layout,
            spacing=settings.io_spacing,
            input_clearance=settings.input_clearance
        )

        print("I/O placement: fixed")

    if settings.routing_mode == "3d":

        expand_routing_volume(
            layout,
            settings.routing
        )

    routing_nets = build_routing_nets(
        placed,
        external_endpoints
    )

    grid = build_routing_grid(
        placed,
        layout,
        routing_nets
    )

    if settings.routing_mode == "3d":

        if settings.escape_length > 0:

            reserved = reserve_escape_channels(
                grid,
                routing_nets,
                length=settings.escape_length
            )

            print(
                f"Escape reservations: {reserved}"
            )

    print(f"Routing mode: {settings.routing_mode}")
    print(f"Routing nets: {len(routing_nets)}")
    print(f"Dimensions: {layout.dimensions}")

    # Preserve the unrouted placement in case
    # iterative routing becomes necessary.
    if settings.iterative:

        base_layout = deepcopy(layout)
        base_grid = deepcopy(grid)

    result = route_all_nets(
        layout,
        grid,
        routing_nets,
        strategy=settings.routing_strategy,
        routing_mode=settings.routing_mode,
        routing_settings=settings.routing
    )

    if settings.routing_mode == "3d":

        errors = validate_routing_3d(
            layout,
            grid,
            result,
            settings.routing
        )

    else:

        errors = validate_routing(
            layout,
            grid,
            result
        )

    # Only perform iterative routing if the
    # initial routing attempt was unsuccessful.
    if (
        settings.iterative
        and settings.routing_mode == "3d"
        and (not result.success or errors)
    ):

        print("\nINITIAL ROUTING INCOMPLETE")
        print("Starting iterative routing...")

        initial_order = [
            net_id
            for net_id in result.failed_nets
        ]

        initial_order.extend(
            net_id
            for net_id in routing_nets
            if net_id not in initial_order
        )

        best = iterative_route(
            base_layout,
            base_grid,
            routing_nets,
            initial_order,
            settings.routing,
            max_attempts=settings.max_attempts
        )

        initial_score = (
            bool(errors),
            len(result.failed_nets),
            result.total_repeaters,
            result.total_dust
        )

        if best.score < initial_score:

            layout = best.layout
            grid = best.grid
            result = best.result
            errors = best.errors

    return (
        layout,
        grid,
        result,
        errors,
        external_endpoints
    )


def compile_circuit(
    input_file,
    top_module,
    output_file,
    settings: CompilerSettings | None = None
):

    if settings is None:
        settings = CompilerSettings()

    start = time.perf_counter()

    # =========================================
    # SYNTHESIS
    # =========================================

    print("\n[1/9] SYNTHESIS")

    json_file = synthesize(
        input_file=input_file,
        top_module=top_module,
        output_file=f"build/{top_module}.json"
    )

    # =========================================
    # NETLIST PARSING
    # =========================================

    print("\n[2/9] NETLIST PARSING")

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

    # =========================================
    # TECHNOLOGY MAPPING
    # =========================================

    print("\n[3/9] TECHNOLOGY MAPPING")

    library = CellLibrary()

    library.load(settings.library_path)

    mapped = map_netlist(
        netlist,
        library
    )

    print(f"Mapped cells: {len(mapped.cells)}")

    # =========================================
    # PHYSICAL PLACEMENT
    # =========================================

    print("\n[4/9] PHYSICAL PLACEMENT")

    placement_start = time.perf_counter()

    placed = None

    cache_hit = False
    cache_saved = False

    use_cache = (
        settings.cache_placement
        or settings.rebuild_placement
    )

    if settings.placement_mode == "connectivity":

        # =====================================
        # ATTEMPT CACHE LOAD
        # =====================================

        if (
            use_cache
            and not settings.rebuild_placement
        ):

            placed = load_placement(
                mapped,
                settings.connectivity
            )

            cache_hit = placed is not None

        elif settings.rebuild_placement:

            print("\nPLACEMENT CACHE REBUILD")
            print("Ignoring existing cached placement.")

        # =====================================
        # SOLVE PLACEMENT ON CACHE MISS
        # =====================================

        if placed is None:

            placed = place_netlist_connectivity(
                mapped,
                settings.connectivity
            )

    elif settings.placement_mode == "stage":

        if use_cache:

            raise ValueError(
                "Placement caching currently "
                "requires connectivity placement."
            )

        placed = place_netlist(
            mapped,
            settings.placement
        )

    else:

        raise ValueError(
            f"Unsupported placement mode: "
            f"{settings.placement_mode}"
        )

    # =========================================
    # VALIDATE PHYSICAL PLACEMENT
    # =========================================

    placement_errors = validate_placement(
        placed
    )

    if placement_errors:

        raise RuntimeError(
            "\n".join(placement_errors)
        )

    # =========================================
    # SAVE NEW PLACEMENT
    # =========================================

    if (
        settings.placement_mode == "connectivity"
        and use_cache
        and not cache_hit
    ):

        try:

            save_placement(
                placed,
                settings.connectivity
            )

            cache_saved = True

        except OSError as error:

            # A cache write failure should not
            # prevent an otherwise valid compilation.
            print(
                f"Placement cache write failed: "
                f"{error}"
            )

    placement_time = (
        time.perf_counter() - placement_start
    )

    print(f"Dimensions: {placed.dimensions}")

    print(
        f"Placement time: "
        f"{placement_time:.3f}s"
    )

    # =========================================
    # CELL ORIENTATION SUMMARY
    # =========================================

    print("\nCELL ORIENTATION SUMMARY")
    print("=" * 50)

    rotation_counts = {
        0: 0,
        90: 0,
        180: 0,
        270: 0
    }

    for instance in mapped.cells.values():

        rotation = instance.rotation

        rotation_counts[rotation] = (
            rotation_counts.get(rotation, 0) + 1
        )

    for rotation, count in sorted(
        rotation_counts.items()
    ):

        print(
            f"{rotation:3d} degrees: "
            f"{count} cells"
        )

    # =========================================
    # PHYSICAL ASSEMBLY
    # =========================================

    print("\n[5/9] PHYSICAL ASSEMBLY")

    layout = assemble_layout(placed)

    print(f"Cell blocks: {len(layout.blocks)}")

    # =========================================
    # ROUTING PREPARATION
    # =========================================

    print("\n[6/9] ROUTING PREPARATION")

    print(
        f"Input clearance: "
        f"{settings.input_clearance}"
    )

    print(
        f"Routing strategy: "
        f"{settings.routing_strategy}"
    )

    # =========================================
    # GLOBAL ROUTING
    # =========================================

    print("\n[7/9] GLOBAL ROUTING")

    routing_start = time.perf_counter()

    (
        layout,
        grid,
        result,
        errors,
        external_endpoints
    ) = route_circuit(
        placed,
        layout,
        settings
    )

    routing_time = (
        time.perf_counter() - routing_start
    )

    # =========================================
    # PHYSICAL VALIDATION
    # =========================================

    print("\n[8/9] PHYSICAL VALIDATION")

    if errors:

        print("Routing DRC failed.")

        for error in errors:
            print(f"  {error}")

        raise RuntimeError(
            "Export blocked by routing DRC."
        )

    print("Routing DRC passed.")

    if not result.success:

        print("\nUNROUTED NETS")

        for net_id, reason in (
            result.failed_nets.items()
        ):

            print(f"  Net {net_id}: {reason}")

        if not settings.allow_partial:

            raise RuntimeError(
                "Incomplete routing. "
                "Use --allow-partial to export "
                "an incomplete circuit."
            )

        output_path = Path(output_file)

        output_file = str(
            output_path.with_name(
                output_path.stem
                + "_partial"
                + output_path.suffix
            )
        )

    # =========================================
    # STRUCTURE EXPORT
    # =========================================

    print("\n[9/9] STRUCTURE EXPORT")

    export_layout = add_io_labels(
        layout,
        external_endpoints
    )

    Path(output_file).parent.mkdir(
        parents=True,
        exist_ok=True
    )

    export_structure(
        layout=export_layout,
        filename=output_file,
        reference_structure=(
            settings.reference_structure
        )
    )

    elapsed = time.perf_counter() - start

    # =========================================
    # COMPILATION SUMMARY
    # =========================================

    print("\n" + "=" * 50)
    print("COMPILATION SUMMARY")
    print("=" * 50)

    print(f"Module: {top_module}")
    print(f"Cells: {len(mapped.cells)}")

    total_nets = (
        len(result.routed_nets)
        + len(result.failed_nets)
    )

    print(f"Routing nets: {total_nets}")

    print(
        f"Routed nets: "
        f"{len(result.routed_nets)}/{total_nets}"
    )

    print(f"Failed nets: {len(result.failed_nets)}")

    print(f"Dust blocks: {result.total_dust}")
    print(f"Repeaters: {result.total_repeaters}")

    print(f"Dimensions: {export_layout.dimensions}")
    print(f"Physical blocks: {len(export_layout.blocks)}")

    print(f"DRC errors: {len(errors)}")

    # Placement cache statistics.
    if not use_cache:

        cache_status = "Disabled"

    elif cache_hit:

        cache_status = "Hit"

    elif cache_saved:

        cache_status = "Miss - Saved"

    else:

        cache_status = "Miss - Not saved"

    print(f"Placement cache: {cache_status}")

    print(f"Placement time: {placement_time:.3f}s")
    print(f"Routing time: {routing_time:.3f}s")
    print(f"Compilation time: {elapsed:.3f}s")

    print(f"Complete routing: {result.success}")
    print(f"Output: {output_file}")

    return result.success


def main():

    parser = argparse.ArgumentParser(
        description=(
            "Compile Verilog designs into "
            "Minecraft redstone circuits."
        )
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
        help="Output Minecraft NBT structure"
    )

    parser.add_argument(
        "--routing-mode",
        choices=("2d", "3d"),
        default="3d"
    )

    parser.add_argument(
        "--strategy",
        choices=(
            "longest_first",
            "shortest_first",
            "fanout_first"
        ),
        default="shortest_first"
    )

    parser.add_argument(
        "--height",
        type=int,
        default=9
    )

    parser.add_argument(
        "--input-clearance",
        type=int,
        default=8
    )

    parser.add_argument(
        "--io-spacing",
        type=int,
        default=3
    )

    parser.add_argument(
        "--channel-width",
        type=int,
        default=6
    )

    parser.add_argument(
        "--cell-spacing",
        type=int,
        default=5
    )

    parser.add_argument(
        "--margin",
        type=int,
        default=6
    )

    parser.add_argument(
        "--escape-length",
        type=int,
        default=2
    )

    parser.add_argument(
        "--iterative",
        action="store_true"
    )

    parser.add_argument(
        "--max-attempts",
        type=int,
        default=20
    )

    parser.add_argument(
        "--allow-partial",
        action="store_true"
    )

    parser.add_argument(
        "--placement",
        choices=["stage", "connectivity"],
        default="stage",
        help="Physical placement algorithm."
    )

    parser.add_argument(
        "--adaptive-io",
        action="store_true",
        help="Optimize external terminal positions."
    )

    parser.add_argument(
        "--horizontal-cost",
        type=int,
        default=1
    )

    parser.add_argument(
        "--vertical-cost",
        type=int,
        default=3
    )

    parser.add_argument(
        "--rotate-cells",
        action="store_true",
        help=(
            "Enable rotation-aware "
            "standard cell placement."
        )
    )

    parser.add_argument(
        "--cache-placement",
        action="store_true",
        help=(
            "Reuse cached physical placement "
            "when available."
        )
    )

    parser.add_argument(
        "--rebuild-placement",
        action="store_true",
        help=(
            "Force placement optimization and "
            "replace the cached result."
        )
    )

    args = parser.parse_args()

    # =========================================
    # VALIDATE ARGUMENTS
    # =========================================

    if args.input_clearance < 0:
        parser.error(
            "Input clearance cannot be negative."
        )

    if args.escape_length < 0:
        parser.error(
            "Escape length cannot be negative."
        )

    if args.height < 3:
        parser.error(
            "Routing height must be at least 3."
        )

    if args.io_spacing < 3:
        parser.error(
            "I/O spacing must be at least 3."
        )

    if args.max_attempts < 1:
        parser.error(
            "Maximum attempts must be positive."
        )

    if args.iterative and args.routing_mode != "3d":
        parser.error(
            "Iterative routing requires 3D mode."
        )

    if (
        args.cache_placement
        or args.rebuild_placement
    ) and args.placement != "connectivity":

        parser.error(
            "Placement caching requires "
            "--placement connectivity."
        )

    if (
        args.rotate_cells
        and args.placement != "connectivity"
    ):

        parser.error(
            "Cell rotation requires "
            "--placement connectivity."
        )

    # =========================================
    # COMPILER SETTINGS
    # =========================================

    settings = CompilerSettings()

    settings.connectivity.rotate_cells = (
        args.rotate_cells
    )

    settings.routing_mode = args.routing_mode
    settings.routing_strategy = args.strategy

    settings.routing.height = args.height

    settings.routing.horizontal_cost = (
        args.horizontal_cost
    )

    settings.routing.vertical_cost = (
        args.vertical_cost
    )

    settings.input_clearance = args.input_clearance
    settings.io_spacing = args.io_spacing

    settings.placement.channel_width = (
        args.channel_width
    )

    settings.placement.cell_spacing = (
        args.cell_spacing
    )

    settings.placement.margin = args.margin

    settings.escape_length = args.escape_length

    settings.iterative = args.iterative
    settings.max_attempts = args.max_attempts

    settings.allow_partial = args.allow_partial

    settings.placement_mode = args.placement

    settings.adaptive_io = args.adaptive_io

    # =========================================
    # PLACEMENT CACHE SETTINGS
    # =========================================

    settings.cache_placement = (
        args.cache_placement
        or args.rebuild_placement
    )

    settings.rebuild_placement = (
        args.rebuild_placement
    )

    # =========================================
    # OUTPUT CONFIGURATION
    # =========================================

    output_file = (
        args.output
        or f"build/{args.top}.nbt"
    )

    try:

        success = compile_circuit(
            args.input,
            args.top,
            output_file,
            settings
        )

    except (ValueError, RuntimeError) as error:

        print(
            f"\nCOMPILATION FAILED: {error}"
        )

        return 1

    return 0 if success else 1


if __name__ == "__main__":
    raise SystemExit(main())