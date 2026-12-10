import unittest
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from math import nan

from planner.domain import (
    METERS_PER_MILE,
    analyze_route,
    classify_weather,
    corridor_grid,
    recommend_routes,
    sample_route,
)

DEPARTURE = datetime(2026, 12, 10, 14, tzinfo=timezone.utc)


def route_fixture(miles=60, duration=4800):
    return {
        "id": "route-a",
        "name": "Route A",
        "coordinates": [[-100, 40], [-99.5, 40], [-99, 40]],
        "progress": [
            {"pointIndex": 0, "distanceMeters": 0, "travelTimeSeconds": 0},
            {"pointIndex": 1, "distanceMeters": miles * METERS_PER_MILE / 2, "travelTimeSeconds": duration * 0.75},
            {"pointIndex": 2, "distanceMeters": miles * METERS_PER_MILE, "travelTimeSeconds": duration},
        ],
        "distanceMeters": miles * METERS_PER_MILE,
        "durationSeconds": duration,
    }


def analyzed_route(risks, miles=60):
    route = route_fixture(miles)
    checkpoints = sample_route(route, 25, DEPARTURE)
    for checkpoint, risk in zip(checkpoints, risks):
        checkpoint["risk"] = risk
    return analyze_route(route, checkpoints)


def ranked_route(identifier, severe=0, high=0, average=0, duration=100, eligible=True, status="eligible"):
    return {
        "id": identifier,
        "name": identifier,
        "exposureMiles": {"severe": severe, "high": high},
        "averageRisk": average,
        "durationSeconds": duration,
        "eligible": eligible,
        "status": status,
    }


class RiskTests(unittest.TestCase):
    def test_weather_cutoffs_with_raw_precision(self):
        cases = (
            (0, [(24.999, 0), (25, 1), (34.5, 1), (35, 2), (44.5, 2), (45, 3), (54.5, 3), (55, 4)]),
            (1, [(0.0999, 0), (0.1, 1), (0.2499, 1), (0.25, 2), (0.4999, 2), (0.5, 3), (1, 3), (1.0001, 4)]),
            (2, [(0.4999, 0), (0.5, 1), (0.9999, 1), (1, 2), (1.9999, 2), (2, 3), (3, 3), (3.0001, 4)]),
        )
        for dimension, thresholds in cases:
            for value, expected in thresholds:
                values = [0, 0, 0, 0]
                values[dimension] = value
                with self.subTest(dimension=dimension, value=value):
                    risk, reasons = classify_weather(*values)
                    self.assertEqual(risk, expected)
                    self.assertTrue(reasons)

    def test_strict_load_boundaries_and_combined_conditions(self):
        for wind, load, expected in (
            (45, 30000, 3), (45, 30001, 4), (54.9, 30001, 4),
            (35, 40000, 2), (35, 40001, 3), (44.9, 40001, 3), (55, 0, 4),
        ):
            with self.subTest(wind=wind, load=load):
                self.assertEqual(classify_weather(wind, 0, 0, load)[0], expected)
        self.assertEqual(classify_weather(35, 1.01, 0, 41000)[0], 4)
        self.assertEqual(classify_weather(45, 0, 3.01, 0)[0], 4)
        self.assertIn("load over 30,000", " ".join(classify_weather(46, 0, 0, 31000)[1]))

    def test_missing_invalid_or_nonfinite_is_unknown(self):
        for value in (None, -1, nan, float("inf"), "0", True):
            for dimension in range(4):
                values = [0, 0, 0, 0]
                values[dimension] = value
                with self.subTest(value=value, dimension=dimension):
                    self.assertIsNone(classify_weather(*values)[0])

    def test_known_no_travel_hazard_survives_other_missing_values(self):
        for values in (
            (55, None, None, 0),
            (46, None, 0, 31000),
            (None, 1.01, 0, 0),
            (None, 0, 3.01, 0),
            (55, 0, 0, None),
        ):
            with self.subTest(values=values):
                risk, reasons = classify_weather(*values)
                self.assertEqual(risk, 4)
                self.assertIn("unavailable", reasons[-1])
        self.assertIsNone(classify_weather(44, None, 0, 41000)[0])


class SamplingTests(unittest.TestCase):
    def test_final_partial_interval_and_endpoints(self):
        route = route_fixture()
        checkpoints = sample_route(route, 25, DEPARTURE)
        self.assertEqual([point["distanceMiles"] for point in checkpoints], [0, 25, 50, 60])
        self.assertEqual(checkpoints[0]["longitude"], -100)
        self.assertEqual(checkpoints[-1]["longitude"], -99)
        self.assertEqual(checkpoints[-1]["eta"], (DEPARTURE + timedelta(seconds=4800)).isoformat())
        self.assertTrue(all(point["risk"] is None for point in checkpoints))

    def test_cumulative_timing_preserves_unequal_speeds(self):
        route = route_fixture(50, 4800)
        for point, expected_minutes in zip(sample_route(route, 25, DEPARTURE), (0, 60, 80)):
            self.assertEqual(datetime.fromisoformat(point["eta"]), DEPARTURE + timedelta(minutes=expected_minutes))
        ten_mile = sample_route(route, 10, DEPARTURE)
        self.assertEqual(datetime.fromisoformat(ten_mile[1]["eta"]), DEPARTURE + timedelta(minutes=24))
        self.assertEqual(datetime.fromisoformat(ten_mile[3]["eta"]), DEPARTURE + timedelta(minutes=64))

    def test_sparse_progress_interpolates_inside_polyline(self):
        route = route_fixture()
        route["progress"] = [route["progress"][0], route["progress"][-1]]
        samples = sample_route(route, 25, DEPARTURE)
        self.assertAlmostEqual(samples[1]["longitude"], -100 + 25 / 60)
        self.assertEqual(datetime.fromisoformat(samples[1]["eta"]), DEPARTURE + timedelta(seconds=2000))

    def test_timezone_offsets_represent_same_instant(self):
        offset_departure = DEPARTURE.astimezone(timezone(timedelta(hours=-6)))
        self.assertEqual(sample_route(route_fixture(), 25, offset_departure), sample_route(route_fixture(), 25, DEPARTURE))
        with self.assertRaises(ValueError):
            sample_route(route_fixture(), 25, DEPARTURE.replace(tzinfo=None))

    def test_duplicate_coordinates_and_zero_distance(self):
        route = route_fixture()
        route["coordinates"].insert(1, route["coordinates"][0])
        route["progress"][1]["pointIndex"] = 2
        route["progress"][2]["pointIndex"] = 3
        self.assertEqual(len(sample_route(route, 25, DEPARTURE)), 4)
        zero = route_fixture(0, 0)
        samples = sample_route(zero, 25, DEPARTURE)
        self.assertEqual(len(samples), 1)
        samples[0]["risk"] = 0
        result = analyze_route(zero, samples)
        self.assertFalse(result["eligible"])
        self.assertIsNone(result["averageRisk"])

    def test_malformed_progress_cannot_invent_eta(self):
        route = route_fixture()
        route["progress"][1]["travelTimeSeconds"] = 5000
        with self.assertRaises(ValueError):
            sample_route(route, 25, DEPARTURE)
        route = route_fixture()
        route["progress"] = route["progress"][:1]
        with self.assertRaises(ValueError):
            sample_route(route, 25, DEPARTURE)


class ExposureTests(unittest.TestCase):
    def test_actual_interval_miles_and_conservative_endpoints(self):
        result = analyzed_route([0, 1, 2, 3])
        self.assertEqual([segment["miles"] for segment in result["segments"]], [25, 25, 10])
        self.assertEqual([segment["risk"] for segment in result["segments"]], [1, 2, 3])
        self.assertEqual(sum(result["exposureMiles"].values()), 60)
        self.assertEqual(result["exposureMiles"]["severe"], 10)
        self.assertAlmostEqual(result["averageRisk"], (25 + 50 + 30) / 60)
        self.assertEqual(result["segments"][0]["coordinates"][0], [-100, 40])
        self.assertIn([-99.5, 40], result["segments"][1]["coordinates"])
        self.assertEqual(result["segments"][-1]["coordinates"][-1], [-99, 40])

    def test_unknown_and_no_travel_do_not_become_recommendable(self):
        unknown = analyzed_route([0, None, 0, 0])
        self.assertEqual(unknown["status"], "unknown")
        self.assertEqual(unknown["exposureMiles"]["unknown"], 50)
        self.assertIsNone(unknown["averageRisk"])
        blocked = analyzed_route([0, 4, None, 0])
        self.assertEqual(blocked["status"], "blocked")
        self.assertEqual(blocked["exposureMiles"]["noTravel"], 50)
        self.assertEqual(blocked["exposureMiles"]["unknown"], 10)
        self.assertFalse(blocked["eligible"])

    def test_weighting_is_by_distance_not_checkpoint_count(self):
        result = analyzed_route([0, 0, 0, 3])
        self.assertAlmostEqual(result["averageRisk"], 0.5)
        self.assertNotEqual(result["averageRisk"], sum([0, 0, 0, 3]) / 4)


class RecommendationTests(unittest.TestCase):
    def test_priorities_are_lexicographic(self):
        pairs = (
            (ranked_route("A", severe=0, high=100, average=3, duration=1000), ranked_route("B", severe=1)),
            (ranked_route("A", high=1, average=3, duration=1000), ranked_route("B", high=2)),
            (ranked_route("A", average=0.5, duration=1000), ranked_route("B", average=0.6)),
            (ranked_route("A", duration=90), ranked_route("B", duration=100)),
        )
        for winner, loser in pairs:
            with self.subTest(winner=winner):
                self.assertEqual(recommend_routes([loser, winner])[0], "A")

    def test_exact_ties_keep_provider_order(self):
        self.assertEqual(recommend_routes([ranked_route("first"), ranked_route("second")])[0], "first")

    def test_no_travel_excluded_and_no_safe_fallback(self):
        blocked = ranked_route("blocked", eligible=False, status="blocked", duration=1)
        unknown = ranked_route("unknown", eligible=False, status="unknown")
        valid = ranked_route("valid", severe=100, duration=10000)
        self.assertEqual(recommend_routes([blocked, valid])[0], "valid")
        self.assertIsNone(recommend_routes([blocked])[0])
        self.assertIsNone(recommend_routes([blocked, unknown])[0])
        self.assertIsNone(recommend_routes([])[0])


class CorridorTests(unittest.TestCase):
    def test_grid_contains_off_route_points_and_is_bounded(self):
        points, spacing = corridor_grid([route_fixture()], 20)
        self.assertTrue(points)
        self.assertLessEqual(len(points), 20)
        self.assertGreaterEqual(spacing, 25)
        self.assertTrue(any(abs(point["latitude"] - 40) > 0.01 for point in points))
        self.assertTrue(all(abs(point["latitude"] - 40) * 69.0934 <= 25 for point in points))

    def test_identical_routes_do_not_duplicate_weather_cells(self):
        route = route_fixture()
        points, spacing = corridor_grid([route])
        duplicate_points, duplicate_spacing = corridor_grid([route, deepcopy(route)])
        self.assertEqual((points, spacing), (duplicate_points, duplicate_spacing))

    def test_empty_and_tight_budget(self):
        self.assertEqual(corridor_grid([]), ([], 25.0))
        self.assertEqual(len(corridor_grid([route_fixture()], 1)[0]), 1)


if __name__ == "__main__":
    unittest.main()
