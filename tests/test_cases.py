"""Automated Phase 2 checks for the PowerBank route finder."""
import sys
import unittest
from pathlib import Path

SRC_ROOT = Path(__file__).resolve().parents[1] / "src"
if str(SRC_ROOT) not in sys.path:
    sys.path.insert(0, str(SRC_ROOT))

from algorithms.astar import a_star_search
from algorithms.ucs import uniform_cost_search
from core.graph import build_graph, load_data
from core.route_analysis import enumerate_simple_routes, summarize_routes
from core.validation import validate_available, validate_station_id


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
