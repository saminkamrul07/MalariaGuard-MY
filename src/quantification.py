"""Educational calculations for independently supplied microscopy counts."""

from math import isfinite


def thick_density(parasites: int, wbc_counted: int, wbc_per_ul: float, *, protocol_complete: bool) -> float:
    if not protocol_complete or wbc_counted < (200 if parasites >= 100 else 500):
        raise ValueError("Insufficient microscopic sampling for a reliable parasite density estimate.")
    if parasites < 0 or not isfinite(wbc_per_ul) or wbc_per_ul <= 0:
        raise ValueError("Supply non-negative counts and a positive WBC concentration.")
    return parasites * wbc_per_ul / wbc_counted


def thin_parasitaemia(infected_rbc: int, rbc_examined: int, *, protocol_complete: bool) -> float:
    if not protocol_complete or rbc_examined <= 0:
        raise ValueError("Insufficient microscopic sampling for a reliable parasitaemia estimate.")
    if not 0 <= infected_rbc <= rbc_examined:
        raise ValueError("Infected cells cannot exceed the total number of cells examined.")
    return 100 * infected_rbc / rbc_examined
