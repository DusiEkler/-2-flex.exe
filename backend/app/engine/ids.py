"""ID assignment for facts and hypotheses.

IDs are assigned by code, never by the model, so they stay stable across revisions.
"""

from collections.abc import Iterable


def next_ids(prefix: str, existing: Iterable[str], count: int) -> list[str]:
    """Return `count` new IDs like "f8", "f9" that continue after the existing ones."""
    numbers = [
        int(i[len(prefix) :])
        for i in existing
        if i.startswith(prefix) and i[len(prefix) :].isdigit()
    ]
    start = max(numbers, default=0) + 1
    return [f"{prefix}{n}" for n in range(start, start + count)]