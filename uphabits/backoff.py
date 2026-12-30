_DELAYS = (1.5, 2, 5, 15, 30)


def next_delay(failures: int) -> float:
    """Seconds without focus to wait before rebuilding the overlay again."""
    return _DELAYS[min(failures, len(_DELAYS) - 1)]
