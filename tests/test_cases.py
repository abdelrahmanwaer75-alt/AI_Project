"""Automated checks for the PowerBank route finder (Phase 2 and Phase 3)."""
import sys
import unittest
from pathlib import Path

SRC_ROOT = Path(__file__).resolve().parents[1] / "src"
if str(SRC_ROOT) not in sys.path:
    sys.path.insert(0, str(SRC_ROOT))

from algorithms.astar import a_star_search
from algorithms.heuristic import heuristic, heuristic_is_safe, heuristic_scale
from algorithms.ucs import uniform_cost_search
from core.experiment import compare_all_pairs, summarize
from core.graph import build_graph, load_data
from core.route_analysis import enumerate_simple_routes, summarize_routes
from core.validation import validate_available, validate_station_id


def cyclic_data():
    """Small network with a cycle, used for the repeated-state test."""
    return {
        "stations": {
            "A": {"name": "A", "x": 0, "y": 0, "available": True},
            "B": {"name": "B", "x": 1, "y": 0, "available": True},
            "C": {"name": "C", "x": 2, "y": 0, "available": True},
            "D": {"name": "D", "x": 1, "y": 1, "available": True},
        },
        "connections": [
            {"from": "A", "to": "B", "cost": 1},
            {"from": "B", "to": "C", "cost": 1},
            {"from": "A", "to": "D", "cost": 5},
            {"from": "D", "to": "C", "cost": 1},
            {"from": "C", "to": "B", "cost": 1},
        ],
    }


class RouteFinderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = load_data()
        cls.stations = cls.data["stations"]
        cls.graph = build_graph(cls.data)

    def assert_both_algorithms_find_cost(self, start, goal, expected_cost):
        results = (
            uniform_cost_search(self.graph, start, goal),
            a_star_search(self.graph, self.stations, start, goal),
        )
        for result in results:
            self.assertEqual(result["status"], "Success")
            self.assertAlmostEqual(result["cost"], expected_cost)
            self.assertEqual(result["route"][0], start)
            self.assertEqual(result["route"][-1], goal)

    # ------------------------------------------------------------------
    # Phase 2 cases: normal routes, unreachable goal, wrong input.
    # ------------------------------------------------------------------
    def test_normal_route_main_gate_to_medical_point(self):
        self.assert_both_algorithms_find_cost("S1", "S6", 15)

    def test_normal_route_main_gate_to_sports_complex(self):
        self.assert_both_algorithms_find_cost("S1", "S5", 12)

    def test_normal_route_library_to_medical_point(self):
        self.assert_both_algorithms_find_cost("S2", "S6", 11)

    def test_disconnected_station_reports_no_route(self):
        for result in (
            uniform_cost_search(self.graph, "S1", "S7"),
            a_star_search(self.graph, self.stations, "S1", "S7"),
        ):
            self.assertEqual(result["status"], "No route")
            self.assertEqual(result["route"], [])
            self.assertIsNone(result["cost"])

    def test_unknown_station_is_rejected_by_search(self):
        for result in (
            uniform_cost_search(self.graph, "S1", "BAD"),
            a_star_search(self.graph, self.stations, "S1", "BAD"),
        ):
            self.assertEqual(result["status"], "Invalid station")
            self.assertEqual(result["route"], [])

    def test_closed_station_is_unavailable_and_unreachable(self):
        valid, _ = validate_station_id("S8", self.stations)
        available, _ = validate_available("S8", self.stations)
        self.assertTrue(valid)
        self.assertFalse(available)
        self.assertEqual(uniform_cost_search(self.graph, "S1", "S8")["status"], "No route")

    def test_same_station_has_zero_cost(self):
        result = uniform_cost_search(self.graph, "S2", "S2")
        self.assertEqual(result["status"], "Success")
        self.assertEqual(result["route"], ["S2"])
        self.assertEqual(result["cost"], 0)
        self.assertEqual(result["path_length"], 0)

    def test_route_listing_has_shortest_and_longest(self):
        routes = enumerate_simple_routes(self.graph, "S1", "S6")
        shortest, longest = summarize_routes(routes)
        self.assertEqual(len(routes), 8)
        self.assertEqual(shortest["cost"], 15)
        self.assertEqual(longest["cost"], 27)

    # ------------------------------------------------------------------
    # Graph validation: wrong data must be rejected, not crash.
    # ------------------------------------------------------------------
    def test_negative_edge_cost_is_rejected(self):
        data = {
            "stations": {
                "A": {"name": "A", "x": 0, "y": 0, "available": True},
                "B": {"name": "B", "x": 1, "y": 0, "available": True},
            },
            "connections": [{"from": "A", "to": "B", "cost": -3}],
        }
        with self.assertRaises(ValueError):
            build_graph(data)

    def test_non_numeric_edge_cost_is_rejected(self):
        data = {
            "stations": {
                "A": {"name": "A", "x": 0, "y": 0, "available": True},
                "B": {"name": "B", "x": 1, "y": 0, "available": True},
            },
            "connections": [{"from": "A", "to": "B", "cost": "cheap"}],
        }
        with self.assertRaises(ValueError):
            build_graph(data)

    def test_connection_to_unknown_station_is_rejected(self):
        data = {
            "stations": {"A": {"name": "A", "x": 0, "y": 0, "available": True}},
            "connections": [{"from": "A", "to": "Z", "cost": 1}],
        }
        with self.assertRaises(ValueError):
            build_graph(data)

    # ------------------------------------------------------------------
    # Repeated states: a cycle must not trap either algorithm.
    # ------------------------------------------------------------------
    def test_repeated_states_do_not_break_search(self):
        data = cyclic_data()
        graph = build_graph(data)
        stations = data["stations"]
        ucs = uniform_cost_search(graph, "A", "C")
        astar = a_star_search(graph, stations, "A", "C")
        for result in (ucs, astar):
            self.assertEqual(result["status"], "Success")
            self.assertEqual(result["cost"], 2)
            self.assertEqual(result["route"], ["A", "B", "C"])
            # Each station is expanded at most once, so the cycle cannot loop.
            self.assertLessEqual(result["expanded_nodes"], len(stations))

    # ------------------------------------------------------------------
    # Phase 3 cases: heuristic admissibility and the UCS / A* comparison.
    # ------------------------------------------------------------------
    def test_raw_euclidean_overestimates_on_sample_data(self):
        scale = heuristic_scale(self.graph, self.stations)
        self.assertLess(scale, 1.0)
        self.assertFalse(heuristic_is_safe(self.graph, self.stations))

    def test_scaled_heuristic_is_admissible_for_every_pair(self):
        scale = heuristic_scale(self.graph, self.stations)
        available = [sid for sid, info in self.stations.items() if info.get("available")]
        for goal in available:
            for node in self.graph:
                remaining = uniform_cost_search(self.graph, node, goal)
                if remaining["cost"] is None:
                    continue
                estimate = scale * heuristic(self.stations[node], self.stations[goal])
                self.assertLessEqual(estimate, remaining["cost"] + 1e-9,
                                     f"h({node}) overestimates the cost to {goal}")

    def test_astar_matches_ucs_optimal_cost_on_every_pair(self):
        for row in compare_all_pairs(self.graph, self.stations):
            self.assertEqual(row["status"], "Success" if row["ucs_cost"] is not None else row["status"])
            if row["ucs_cost"] is not None:
                self.assertAlmostEqual(row["ucs_cost"], row["astar_cost"])

    def test_astar_never_expands_more_nodes_than_ucs(self):
        rows = compare_all_pairs(self.graph, self.stations)
        for row in rows:
            self.assertLessEqual(row["astar_expanded"], row["ucs_expanded"],
                                 f"A* expanded more nodes for {row['start']}->{row['goal']}")

    def test_astar_saves_expansions_overall(self):
        summary = summarize(compare_all_pairs(self.graph, self.stations))
        self.assertTrue(summary["same_cost"])
        self.assertGreater(summary["astar_fewer"], 0)
        self.assertEqual(summary["astar_more"], 0)
        self.assertLess(summary["astar_expanded"], summary["ucs_expanded"])


class TeeStream:
    """Write the test report to the console and a saved result file."""

    def __init__(self, *streams):
        self.streams = streams

    def write(self, text):
        for stream in self.streams:
            stream.write(text)
        return len(text)

    def flush(self):
        for stream in self.streams:
            stream.flush()


if __name__ == "__main__":
    result_path = Path(__file__).with_name("test_results.txt")
    with result_path.open("w", encoding="utf-8") as result_file:
        runner = unittest.TextTestRunner(
            stream=TeeStream(sys.stderr, result_file), verbosity=2
        )
        result = runner.run(unittest.defaultTestLoader.loadTestsFromTestCase(RouteFinderTests))
    raise SystemExit(0 if result.wasSuccessful() else 1)
