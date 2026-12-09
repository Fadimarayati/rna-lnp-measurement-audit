"""Construct a counterexample to identifying particle occupancy from bulk RNA alone."""

from collections import Counter


def witness(total=1000, enclosed=900, particles=100, occupied=23):
    """Use integer, equal-mass accounting units, with no assumed per-particle capacity.

    The output is a mathematical allocation, not a model fit to an experimental lot.
    """
    if any(
        type(x) is not int or not 0 <= x <= 10000
        for x in (total, enclosed, particles, occupied)
    ):
        raise ValueError("Use integer counts between 0 and 10000.")
    if not total or not particles or enclosed > total:
        raise ValueError("Invalid reference pool.")
    lower, upper = int(enclosed > 0), min(enclosed, particles)
    if not lower <= occupied <= upper:
        raise ValueError(f"The occupied count must lie between {lower} and {upper}.")
    bins = Counter({0: particles - occupied})
    if occupied:
        q, r = divmod(enclosed, occupied)
        bins[q] += occupied - r
        bins[q + 1] += r
    return {
        "total": total,
        "enclosed": enclosed,
        "particles": particles,
        "occupied": occupied,
        "bulk_percent": 100 * enclosed / total,
        "occupancy_percent": 100 * occupied / particles,
        "min_occupied": lower,
        "max_occupied": upper,
        "histogram": [
            [copies, count] for copies, count in sorted(bins.items()) if count
        ],
    }
