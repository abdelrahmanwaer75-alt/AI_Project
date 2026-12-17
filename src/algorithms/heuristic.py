"""Heuristic calculations for A*.

The course project uses the straight-line (Euclidean) distance between two
stations as the estimate of the remaining cost. That estimate is only usable
by A* if it never overestimates the real remaining path cost. On this sample
network the connection costs are illustrative and a few of them are cheaper
than the straight line between their endpoints, so the raw distance would
overestimate and A* could return a route that is not optimal.

Instead of switching the heuristic off (which turns A* into UCS and makes the
comparison meaningless), the estimate is scaled by the largest factor k that
keeps it admissible on this graph:

    h(n) = k * euclidean(n, goal)

For every open connection the straight-line distance d(u, v) and the cost
c(u, v) give a ratio c/d. Taking k as the smallest ratio means
k * d(u, v) <= c(u, v) for every connection, and by the triangle inequality
k * euclidean(n, goal) is never larger than the cost of the cheapest route
from n to the goal. The estimate therefore stays a true lower bound, A* keeps
returning optimal routes, and it still uses the geometry to guide the search.
"""
import math


def heuristic(station1, station2):
    """Euclidean distance between two station dictionaries."""
    dx = station1["x"] - station2["x"]
    dy = station1["y"] - station2["y"]
    return math.sqrt(dx * dx + dy * dy)


def heuristic_scale(graph, stations):
    """Largest factor k in [0, 1] that keeps k * Euclidean admissible.

    The factor is the smallest cost/distance ratio over all open connections,
    capped at 1.0 (a factor above 1 would let the estimate overestimate, and
    it is not needed when the raw distance already fits the costs). A
    connection of zero length carries no geometric information and is skipped.
    """
    scale = 1.0
    for source, neighbors in graph.items():
        for destination, cost in neighbors:
            distance = heuristic(stations[source], stations[destination])
            if distance <= 0:
                continue
            ratio = cost / distance
            if ratio < scale:
                scale = ratio
    return max(0.0, scale)


def heuristic_is_safe(graph, stations):
    """True when the raw Euclidean distance is already admissible."""
    return heuristic_scale(graph, stations) >= 1.0 - 1e-12
