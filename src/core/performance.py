"""Small helpers for consistent performance reporting."""
import time


def start_timer():
    return time.perf_counter()


def elapsed_ms(start_time):
    return (time.perf_counter() - start_time) * 1000.0


def make_result(route, cost, expanded, generated, duration_ms, status, extra=None):
    """Create the common result structure returned by both algorithms.

    ``extra`` carries algorithm-specific fields (A* adds its heuristic scale)
    without giving UCS fields that do not apply to it.
    """
    result = {
        "route": route,
        "cost": cost,
        "expanded_nodes": expanded,
        "generated_nodes": generated,
        "path_length": max(0, len(route) - 1),
        "execution_time_ms": duration_ms,
        "status": status,
    }
    if extra:
        result.update(extra)
    return result
