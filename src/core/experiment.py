"""Compare UCS and A* on every ordered pair of available stations.

This is the experiment the project reports in Phase 3: both algorithms solve
the same problems and the table shows the search effort each one needs.
"""
from algorithms.astar import a_star_search
from algorithms.ucs import uniform_cost_search


def compare_all_pairs(graph, stations):
    """Run UCS and A* for every ordered pair of available stations."""
    available = [sid for sid, info in stations.items() if info.get("available", False)]
    rows = []
    for start in available:
        for goal in available:
            if start == goal:
                continue
            ucs = uniform_cost_search(graph, start, goal)
            astar = a_star_search(graph, stations, start, goal)
            rows.append({
                "start": start,
                "goal": goal,
                "status": ucs["status"],
                "ucs_cost": ucs["cost"],
                "astar_cost": astar["cost"],
                "ucs_expanded": ucs["expanded_nodes"],
                "astar_expanded": astar["expanded_nodes"],
                "ucs_generated": ucs["generated_nodes"],
                "astar_generated": astar["generated_nodes"],
                "path_length": ucs["path_length"],
                "ucs_ms": ucs["execution_time_ms"],
                "astar_ms": astar["execution_time_ms"],
                "heuristic_scale": astar.get("heuristic_scale"),
            })
    return rows


def summarize(rows):
    """Totals and agreement checks for a list of comparison rows."""
    routed = [row for row in rows if row["status"] == "Success"]
    ucs_expanded = sum(row["ucs_expanded"] for row in rows)
    astar_expanded = sum(row["astar_expanded"] for row in rows)
    return {
        "pairs": len(rows),
        "routed": len(routed),
        "unreachable": len(rows) - len(routed),
        "ucs_expanded": ucs_expanded,
        "astar_expanded": astar_expanded,
        "ucs_generated": sum(row["ucs_generated"] for row in rows),
        "astar_generated": sum(row["astar_generated"] for row in rows),
        "astar_fewer": sum(1 for row in routed if row["astar_expanded"] < row["ucs_expanded"]),
        "ties": sum(1 for row in routed if row["astar_expanded"] == row["ucs_expanded"]),
        "astar_more": sum(1 for row in routed if row["astar_expanded"] > row["ucs_expanded"]),
        "same_cost": all(abs(row["ucs_cost"] - row["astar_cost"]) < 1e-9 for row in routed),
        "saved_percent": (100.0 * (ucs_expanded - astar_expanded) / ucs_expanded) if ucs_expanded else 0.0,
    }


HEADER = (
    "Start  Goal  Status         UCS cost  A* cost  UCS exp  A* exp  UCS gen  A* gen  UCS ms   A* ms"
)
RULE = "-" * len(HEADER)


def _cell(value, width, right=True):
    text = "N/A" if value is None else (f"{value:g}" if isinstance(value, float) else str(value))
    return text.rjust(width) if right else text.ljust(width)


def format_table(rows):
    """Fixed-width table of the comparison rows."""
    lines = [HEADER, RULE]
    for row in rows:
        lines.append(
            "  ".join((
                _cell(row["start"], 5, False),
                _cell(row["goal"], 4, False),
                _cell(row["status"], 14, False),
                _cell(row["ucs_cost"], 8),
                _cell(row["astar_cost"], 7),
                _cell(row["ucs_expanded"], 7),
                _cell(row["astar_expanded"], 6),
                _cell(row["ucs_generated"], 7),
                _cell(row["astar_generated"], 6),
                _cell(round(row["ucs_ms"], 4), 8),
                _cell(round(row["astar_ms"], 4), 8),
            ))
        )
    return "\n".join(lines)


def format_summary(summary):
    """Human-readable summary of the whole experiment."""
    return "\n".join((
        f"Station pairs tested: {summary['pairs']} "
        f"({summary['routed']} with a route, {summary['unreachable']} unreachable)",
        f"Expanded nodes: UCS {summary['ucs_expanded']} vs A* {summary['astar_expanded']} "
        f"({summary['saved_percent']:.1f}% fewer for A*)",
        f"Generated nodes: UCS {summary['ucs_generated']} vs A* {summary['astar_generated']}",
        f"Pairs where A* expanded fewer nodes: {summary['astar_fewer']}, "
        f"equal: {summary['ties']}, more: {summary['astar_more']}",
        f"Both algorithms return the same optimal cost on every routed pair: {summary['same_cost']}",
    ))
