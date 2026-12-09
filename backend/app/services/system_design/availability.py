# ruff: noqa: E501  (prose strings are one per line)
"""Availability arithmetic (ADR 0023). Plain formulas, applied only to numbers the owner supplies.

In series every component must work, so availabilities multiply. In parallel the system fails only if
all copies fail. These assume independent failures, which real systems only approximate."""

SECONDS_PER_YEAR = 365 * 24 * 3600


def series(availabilities: list[float]) -> float:
    """Percentages in (0, 100]; the combined availability in per cent."""
    result = 1.0
    for a in availabilities:
        result *= a / 100
    return result * 100


def parallel(availabilities: list[float]) -> float:
    failing = 1.0
    for a in availabilities:
        failing *= 1 - a / 100
    return (1 - failing) * 100


def downtime_seconds_per_year(availability: float) -> float:
    return SECONDS_PER_YEAR * (1 - availability / 100)


def describe(seconds: float) -> str:
    if seconds < 60:
        return f"{seconds:.0f} seconds"
    if seconds < 3600:
        return f"{seconds / 60:.1f} minutes"
    if seconds < 86400 * 2:
        return f"{seconds / 3600:.1f} hours"
    return f"{seconds / 86400:.1f} days"


def illustrate(target: float, single_points: list[str]) -> dict:
    """What the owner's target means, and what it becomes if each single point of failure met the target
    on its own and they sit in series. Nothing here is measured: it is arithmetic on the owner's input."""
    allowed = downtime_seconds_per_year(target)
    combined = series([target] * len(single_points)) if single_points else target
    return {
        "target_percent": target,
        "allowed_downtime_per_year": describe(allowed),
        "single_points": single_points,
        "combined_percent_in_series": round(combined, 4),
        "combined_downtime_per_year": describe(downtime_seconds_per_year(combined)),
        "note": (
            "Illustration from the owner's target, not a measurement. Failures are assumed independent, "
            "and each listed component is assumed to meet the target on its own."
        ),
    }
