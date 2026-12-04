from itertools import permutations, product
from math import factorial

from mapping.mapped_netlist import MappedNetlist


def get_io_order(mapped: MappedNetlist):

    inputs = []
    outputs = []

    for port in mapped.logical_netlist.ports.values():

        for index in range(len(port.bits)):

            key = (port.name, index)

            if port.direction == "input":
                inputs.append(key)

            elif port.direction == "output":
                outputs.append(key)

    return inputs, outputs


def count_io_candidates(mapped: MappedNetlist):

    inputs, outputs = get_io_order(mapped)

    return (
        factorial(len(inputs))
        * factorial(len(outputs))
    )


def generate_io_candidates(
    mapped: MappedNetlist,
    max_candidates: int = 100
):

    inputs, outputs = get_io_order(mapped)

    total = count_io_candidates(mapped)

    if total > max_candidates:

        raise ValueError(
            f"I/O search requires {total} candidates. "
            f"Limit is {max_candidates}."
        )

    for input_order, output_order in product(
        permutations(inputs),
        permutations(outputs)
    ):

        yield (
            list(input_order),
            list(output_order)
        )