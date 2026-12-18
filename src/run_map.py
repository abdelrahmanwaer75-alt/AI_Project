"""Write an HTML map of a route between two stations.

Examples:
    python src/run_map.py                        # asks for the two stations
    python src/run_map.py --start S1 --goal S6    # no questions asked
    python src/run_map.py --start S1 --goal S6 --algorithm astar --output my_map.html

The route, its cost and the search effort come from the same UCS and A* code
the rest of the project uses; this script only renders them on a map.
"""
import argparse
import sys
from pathlib import Path

from algorithms.astar import a_star_search
from algorithms.ucs import uniform_cost_search
from core import map_export
from core.graph import build_graph, load_data
from core.path_utils import format_route
from core.validation import read_station, validate_available, validate_station_id

ALGORITHMS = ("compare", "ucs", "astar")


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description="Write an HTML map of the route between two PowerBank stations.",
    )
    parser.add_argument("--start", help="starting station ID, for example S1")
    parser.add_argument("--goal", help="destination station ID, for example S6")
    parser.add_argument(
        "--algorithm", choices=ALGORITHMS, default="compare",
        help="which search to draw and report (default: both, compared)",
    )
    parser.add_argument(
        "--output", help="where to write the HTML file "
                         "(default: output/route_map_<start>_<goal>.html)",
    )
    parser.add_argument(
        "--place", default=map_export.DEFAULT_PLACE,
        help="place name printed on the map (default: %(default)s)",
    )
    return parser.parse_args(argv)


def ask_station(value, prompt, stations):
    """Use the value from the command line, or ask until it is valid."""
    if value:
        station_id = value.strip().upper()
        valid, message = validate_station_id(station_id, stations)
        if not valid:
            raise SystemExit(message)
        available, message = validate_available(station_id, stations)
        if not available:
            raise SystemExit(message)
        return station_id
    return read_station(prompt, stations)


def main(argv=None):
    args = parse_args(argv)
    data = load_data()
    stations = data["stations"]
    graph = build_graph(data)

    start = ask_station(args.start, "Enter starting station ID: ", stations)
    goal = ask_station(args.goal, "Enter destination station ID: ", stations)

    results = []
    route = []
    if args.algorithm in ("compare", "ucs"):
        ucs_result = uniform_cost_search(graph, start, goal)
        results.append(("UCS", ucs_result))
        route = ucs_result["route"] or route
    if args.algorithm in ("compare", "astar"):
        astar_result = a_star_search(graph, stations, start, goal)
        results.append(("A*", astar_result))
        route = route or astar_result["route"]

    if not route:
        print("No route exists between {} and {}.".format(start, goal))
        print("Nothing was written.")
        return 1

    title = "PowerBank route map: {} to {}".format(
        stations[start].get("name", start), stations[goal].get("name", goal)
    )
    output = Path(args.output) if args.output else map_export.default_output_path(start, goal)
    path = map_export.write_map(
        data, route, output, place=args.place, title=title, results=results,
    )

    print("Route:", format_route(route, stations))
    for name, result in results:
        print("{}: status {}, cost {}, expanded {}, generated {}".format(
            name, result["status"],
            "{:g}".format(result["cost"]) if result["cost"] is not None else "N/A",
            result["expanded_nodes"], result["generated_nodes"],
        ))
    print("Map written to:", path)
    print("Open it in a browser. The page downloads the map library and the map")
    print("tiles when it is opened, so viewing it needs an internet connection.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
