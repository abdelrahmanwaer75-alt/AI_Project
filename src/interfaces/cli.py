"""Command-line application: PowerBank Intelligent Route Finder."""
from algorithms.ucs import uniform_cost_search
from algorithms.astar import a_star_search
from core import map_export
from core.experiment import compare_all_pairs, format_summary, format_table, summarize
from core.graph import load_data, build_graph, get_available_stations, display_name
from core.validation import read_station, validate_graph
from core.path_utils import format_route


def display_stations(stations):
    print("\nID   Station                       Coordinates   Availability")
    print("-" * 68)
    for sid, info in stations.items():
        status = "Available" if info.get("available") else "Unavailable"
        print(f"{sid:<4} {info['name']:<29} ({info['x']}, {info['y']})       {status}")


def display_connections(graph, stations):
    print("\nStation connections (open connections only):")
    for sid, neighbors in graph.items():
        details = ", ".join(
            f"{display_name(stations, other)} [{other}: {cost:g}]"
            for other, cost in neighbors
        ) or "No open connections"
        print(f"{sid} - {display_name(stations, sid)}: {details}")


def show_result(result, stations, algorithm):
    print(f"\n--- {algorithm} Result ---")
    print("Status:", result["status"])
    print("Route:", format_route(result["route"], stations))
    print("Total cost:", f"{result['cost']:g}" if result["cost"] is not None else "N/A")
    print("Expanded nodes:", result["expanded_nodes"])
    print("Generated nodes:", result["generated_nodes"])
    print("Path length (edges):", result["path_length"])
    print(f"Execution time: {result['execution_time_ms']:.6f} ms")
    if result.get("heuristic_scale") is not None:
        print(f"Heuristic: {result['heuristic_scale']:.4f} x straight-line distance")
    if result["status"] == "Success":
        print("Map: menu option 8 writes this route to an HTML map.")


def choose_pair(stations):
    start = read_station("Enter starting station ID: ", stations)
    goal = read_station("Enter destination station ID: ", stations)
    return start, goal


def compare_results(ucs_result, astar_result, stations):
    print("\n{:<20} | {:<27} | {:<27}".format("Metric", "UCS", "A*"))
    print("-" * 80)
    rows = [
        ("Route", format_route(ucs_result["route"], stations), format_route(astar_result["route"], stations)),
        ("Total cost", ucs_result["cost"], astar_result["cost"]),
        ("Expanded nodes", ucs_result["expanded_nodes"], astar_result["expanded_nodes"]),
        ("Generated nodes", ucs_result["generated_nodes"], astar_result["generated_nodes"]),
        ("Path length (edges)", ucs_result["path_length"], astar_result["path_length"]),
        ("Execution time (ms)", f"{ucs_result['execution_time_ms']:.6f}", f"{astar_result['execution_time_ms']:.6f}"),
        ("Search status", ucs_result["status"], astar_result["status"]),
    ]
    scale = astar_result.get("heuristic_scale")
    if scale is not None:
        rows.insert(5, ("Heuristic scale", "none (g only)", f"{scale:.4f} x distance"))
    for metric, left, right in rows:
        print("{:<20} | {:<27} | {:<27}".format(metric, str(left), str(right)))
    if ucs_result["cost"] is not None and astar_result["cost"] is not None:
        print("\nSame optimal cost:", abs(ucs_result["cost"] - astar_result["cost"]) < 1e-9)
    if ucs_result["expanded_nodes"] < astar_result["expanded_nodes"]:
        print("UCS expanded fewer nodes in this run.")
    elif astar_result["expanded_nodes"] < ucs_result["expanded_nodes"]:
        print("A* expanded fewer nodes in this run.")
    else:
        print("Both algorithms expanded the same number of nodes.")


def run_experiment(graph, stations):
    rows = compare_all_pairs(graph, stations)
    print()
    print(format_table(rows))
    print()
    print(format_summary(summarize(rows)))


def write_route_map(graph, stations, data):
    """Ask for two stations and write the chosen route to an HTML map."""
    start, goal = choose_pair(stations)
    ucs_result = uniform_cost_search(graph, start, goal)
    astar_result = a_star_search(graph, stations, start, goal)
    results = [("UCS", ucs_result), ("A*", astar_result)]
    route = ucs_result["route"] or astar_result["route"]
    if not route:
        print(f"\nNo route exists between {start} and {goal}. Nothing was written.")
        return None
    title = "PowerBank route map: {} to {}".format(
        stations[start].get("name", start), stations[goal].get("name", goal)
    )
    path = map_export.write_map(
        data, route, map_export.default_output_path(start, goal),
        title=title, results=results,
    )
    print("\nRoute:", format_route(route, stations))
    print(f"Total cost: {ucs_result['cost']:g}")
    print("Map written to:", path)
    print("Open the file in a browser. The page downloads the map library and")
    print("the map tiles when it opens, so viewing it needs an internet connection.")
    return path


def main():
    data = load_data()
    stations = data["stations"]
    graph = build_graph(data)
    validate_graph(graph)

    while True:
        print("\n==================================")
        print(" POWERBANK INTELLIGENT ROUTE FINDER")
        print("==================================")
        print("1. Display all stations")
        print("2. Display station connections")
        print("3. Find route using UCS")
        print("4. Find route using A*")
        print("5. Compare UCS and A*")
        print("6. Display available stations")
        print("7. Compare UCS and A* on every station pair (table)")
        print("8. Write a route map (HTML file)")
        print("9. Exit")
        choice = input("Choose an option (1-9): ").strip()

        if choice == "1":
            display_stations(stations)
        elif choice == "2":
            display_connections(graph, stations)
        elif choice in ("3", "4", "5"):
            start, goal = choose_pair(stations)
            if choice == "3":
                show_result(uniform_cost_search(graph, start, goal), stations, "UCS")
            elif choice == "4":
                show_result(a_star_search(graph, stations, start, goal), stations, "A*")
            else:
                ucs_result = uniform_cost_search(graph, start, goal)
                astar_result = a_star_search(graph, stations, start, goal)
                compare_results(ucs_result, astar_result, stations)
        elif choice == "6":
            print("\nAvailable stations:")
            for sid in get_available_stations(stations):
                print(f"{sid}: {stations[sid]['name']}")
        elif choice == "7":
            run_experiment(graph, stations)
        elif choice == "8":
            write_route_map(graph, stations, data)
        elif choice == "9":
            print("Thank you for using PowerBank Intelligent Route Finder.")
            break
        else:
            print("Invalid menu option. Please enter a number from 1 to 9.")


if __name__ == "__main__":
    main()
