import hashlib
import json

from dataclasses import asdict
from pathlib import Path
from tempfile import NamedTemporaryFile

from mapping.mapped_netlist import MappedNetlist

from .placed_netlist import PlacedNetlist
from .placer import validate_placement

from .connectivity.settings import (
    ConnectivityPlacementSettings
)


CACHE_VERSION = 2

CACHE_DIRECTORY = Path(
    "build/cache/placement"
)


def generate_placement_fingerprint(
    mapped: MappedNetlist,
    settings: ConnectivityPlacementSettings
) -> str:

    netlist = mapped.logical_netlist

    logical_data = {
        "name": netlist.name,

        "ports": [
            asdict(port)
            for port in netlist.ports.values()
        ],

        "cells": [
            asdict(cell)
            for cell in netlist.cells.values()
        ],

        "nets": [
            asdict(net)
            for net in netlist.nets.values()
        ]
    }

    physical_data = {}

    for name, instance in mapped.cells.items():

        original = instance.original_cell

        if original is None:
            original = instance.physical_cell

        physical_data[name] = asdict(original)

    data = {
        "cache_version": CACHE_VERSION,
        "logical_netlist": logical_data,
        "physical_cells": physical_data,
        "placement_settings": asdict(settings)
    }

    serialized = json.dumps(
        data,
        sort_keys=True,
        separators=(",", ":")
    )

    return hashlib.sha256(
        serialized.encode("utf-8")
    ).hexdigest()


def get_cache_path(
    mapped: MappedNetlist,
    fingerprint: str
) -> Path:

    return CACHE_DIRECTORY / (
        f"{mapped.logical_netlist.name}_"
        f"{fingerprint}.json"
    )


def save_placement(
    placed: PlacedNetlist,
    settings: ConnectivityPlacementSettings
) -> Path:

    mapped = placed.mapped_netlist

    errors = validate_placement(placed)

    if errors:
        raise ValueError(
            "Cannot cache invalid placement."
        )

    fingerprint = generate_placement_fingerprint(
        mapped,
        settings
    )

    path = get_cache_path(
        mapped,
        fingerprint
    )

    path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    cells = {}

    for name, instance in mapped.cells.items():

        if instance.origin is None:
            raise ValueError(
                f"Cannot cache unplaced cell: {name}"
            )

        cells[name] = {
            "origin": instance.origin,
            "rotation": instance.rotation
        }

    data = {
        "cache_version": CACHE_VERSION,
        "fingerprint": fingerprint,
        "module": mapped.logical_netlist.name,
        "dimensions": placed.dimensions,
        "stages": placed.stages,
        "cells": cells
    }

    # Atomically replace the cache file.
    temporary = None

    try:

        with NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=path.parent,
            suffix=".tmp",
            delete=False
        ) as file:

            temporary = Path(file.name)

            json.dump(
                data,
                file,
                indent=4
            )

        temporary.replace(path)

    finally:

        if temporary is not None:
            temporary.unlink(missing_ok=True)

    print("\nPLACEMENT CACHE SAVED")
    print("=" * 50)
    print(f"Path: {path}")
    print(f"Fingerprint: {fingerprint[:16]}")
    print(f"Cells: {len(cells)}")
    print(f"Dimensions: {placed.dimensions}")

    return path


def load_placement(
    mapped: MappedNetlist,
    settings: ConnectivityPlacementSettings
) -> PlacedNetlist | None:

    fingerprint = generate_placement_fingerprint(
        mapped,
        settings
    )

    path = get_cache_path(
        mapped,
        fingerprint
    )

    if not path.is_file():

        print("\nPLACEMENT CACHE MISS")
        print(f"Fingerprint: {fingerprint[:16]}")

        return None

    # Preserve the original mapped state in case
    # cache validation fails.
    previous_state = {
        name: (
            instance.origin,
            instance.rotation,
            instance.physical_cell
        )
        for name, instance in mapped.cells.items()
    }

    try:

        with path.open(
            "r",
            encoding="utf-8"
        ) as file:

            data = json.load(file)

        # Validate cache metadata.
        if data["cache_version"] != CACHE_VERSION:
            raise ValueError(
                "Cache version mismatch."
            )

        if data["fingerprint"] != fingerprint:
            raise ValueError(
                "Cache fingerprint mismatch."
            )

        if data["module"] != mapped.logical_netlist.name:
            raise ValueError(
                "Cached module mismatch."
            )

        cells = data["cells"]

        if set(cells) != set(mapped.cells):
            raise ValueError(
                "Cached cell membership mismatch."
            )

        dimensions = tuple(
            data["dimensions"]
        )

        if (
            len(dimensions) != 3
            or any(
                type(value) is not int or value < 1
                for value in dimensions
            )
        ):
            raise ValueError(
                "Invalid cached dimensions."
            )

        stages = data["stages"]

        if set(stages) != set(mapped.cells):
            raise ValueError(
                "Cached stage membership mismatch."
            )

        if any(
            type(stage) is not int or stage < 1
            for stage in stages.values()
        ):
            raise ValueError(
                "Invalid cached stage assignment."
            )

        allowed_rotations = (
            settings.allowed_rotations
            if settings.rotate_cells
            else (0,)
        )

        # Restore cell positions and orientations.
        for name, cached_cell in cells.items():

            origin = tuple(
                cached_cell["origin"]
            )

            rotation = cached_cell["rotation"]

            if (
                len(origin) != 3
                or any(
                    type(value) is not int or value < 0
                    for value in origin
                )
            ):
                raise ValueError(
                    f"Invalid cached origin: {name}"
                )

            if (
                type(rotation) is not int
                or rotation not in allowed_rotations
            ):
                raise ValueError(
                    f"Invalid cached rotation: {name}"
                )

            instance = mapped.cells[name]

            instance.set_rotation(rotation)
            instance.origin = origin

        placed = PlacedNetlist(
            mapped_netlist=mapped,
            stages=stages,
            dimensions=dimensions
        )

        # Validate restored physical geometry.
        errors = validate_placement(placed)

        if errors:
            raise ValueError(
                "\n".join(errors)
            )

    except (
        OSError,
        ValueError,
        RuntimeError,
        KeyError,
        TypeError,
        AttributeError
    ) as error:

        # Restore mapped state before rebuilding.
        for name, state in previous_state.items():

            origin, rotation, physical_cell = state

            instance = mapped.cells[name]

            instance.origin = origin
            instance.rotation = rotation
            instance.physical_cell = physical_cell

        print("\nPLACEMENT CACHE INVALID")
        print(f"Reason: {error}")
        print("Rebuilding placement.")

        return None

    print("\nPLACEMENT CACHE HIT")
    print("=" * 50)
    print(f"Path: {path}")
    print(f"Fingerprint: {fingerprint[:16]}")
    print(f"Cells: {len(mapped.cells)}")
    print(f"Dimensions: {placed.dimensions}")
    print("Placement solvers skipped.")

    return placed