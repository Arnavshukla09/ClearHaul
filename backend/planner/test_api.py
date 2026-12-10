from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import requests
from django.core.cache import cache
from django.test import SimpleTestCase, override_settings
from rest_framework.test import APIClient

from .example import CHICAGO, DETROIT, example_routes
from .providers import (
    OutboundBudget,
    ProviderError,
    _forecast_batch,
    normalize_routes,
    request_json,
    weather_at,
)


class ApiTests(SimpleTestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.payload = {
            "origin": CHICAGO, "destination": DETROIT,
            "departureAt": (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat(),
            "loadLb": 35000, "spacingMiles": 25, "mode": "example",
        }

    @override_settings(TOMTOM_API_KEY="")
    def test_health_is_available_without_provider_key(self):
        response = self.client.get("/api/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok", "routingConfigured": False})

    @override_settings(TOMTOM_API_KEY="")
    def test_live_plan_reports_missing_key_without_synthetic_fallback(self):
        self.payload["mode"] = "live"
        response = self.client.post("/api/plan", self.payload, format="json")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["error"]["code"], "routing_not_configured")
        self.assertNotIn("routes", response.json())

    def test_example_exercises_full_shared_domain_contract(self):
        response = self.client.post("/api/plan", self.payload, format="json")
        self.assertEqual(response.status_code, 200, response.content)
        body = response.json()
        self.assertEqual(body["mode"], "example")
        self.assertEqual(len(body["routes"]), 3)
        self.assertTrue(any("synthetic" in message for message in body["warnings"]))
        self.assertEqual(len({str(route["coordinates"]) for route in body["routes"]}), 3)
        self.assertTrue(body["recommendedRouteId"])
        self.assertGreater(len(body["corridor"]["points"]), 5)
        for point in body["corridor"]["points"]:
            self.assertEqual(len(point["risks"]), 49)
        for route in body["routes"]:
            self.assertAlmostEqual(sum(route["exposureMiles"].values()), route["distanceMiles"], places=6)
            self.assertTrue(route["checkpoints"][0]["forecastAt"])

    def test_rejects_ambiguous_timezone_and_invalid_inputs(self):
        variants = [
            {"departureAt": "2026-12-10T11:00:00"},
            {"departureAt": "2026-13-99T11:00:00+00:00"},
            {"departureAt": (datetime.now(timezone.utc) + timedelta(days=4)).isoformat()},
            {"loadLb": -1}, {"loadLb": "NaN"}, {"spacingMiles": 30},
            {"destination": CHICAGO},
        ]
        for variant in variants:
            with self.subTest(variant=variant):
                response = self.client.post("/api/plan", {**self.payload, **variant}, format="json")
                self.assertEqual(response.status_code, 400)
                self.assertIn("fields", response.json()["error"])

    @patch("planner.planning.get_forecasts", side_effect=ProviderError("provider_timeout", "Try later"))
    @patch("planner.planning.get_routes", return_value=example_routes()[:2])
    def test_live_fewer_routes_and_weather_failure_stay_unknown(self, _routing, _weather):
        self.payload["mode"] = "live"
        response = self.client.post("/api/plan", self.payload, format="json")
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(len(body["routes"]), 2)
        self.assertIsNone(body["recommendedRouteId"])
        self.assertTrue(all(route["status"] == "unknown" for route in body["routes"]))
        self.assertTrue(any("2 distinct" in message for message in body["warnings"]))
        self.assertTrue(body["corridor"]["warning"])

    def test_place_query_bounds(self):
        self.assertEqual(self.client.get("/api/places?q=IL").status_code, 400)


class ProviderTests(SimpleTestCase):
    def hourly(self):
        return {"time": [0, 3600, 7200], "wind_speed_10m": [10, 20, 40],
                "rain": [0.1, 0.2, 0.4], "showers": [0, 0.05, 0.1], "snowfall": [0, 1, 2]}

    def test_hourly_lookup_uses_preceding_interval_and_interpolated_wind(self):
        hourly = self.hourly()
        at_hour = weather_at(hourly, 3600)
        self.assertEqual(at_hour["windMph"], 20)
        self.assertAlmostEqual(at_hour["rainInHour"], 0.25)
        between = weather_at(hourly, 5400)
        self.assertEqual(between["windMph"], 30)
        self.assertEqual(between["rainInHour"], 0.5)
        self.assertEqual(between["snowInHour"], 2)
        self.assertIsNone(weather_at(hourly, 7201)["windMph"])
        self.assertIsNone(weather_at(hourly, -1)["windMph"])

    def test_missing_and_invalid_weather_remain_unknown(self):
        hourly = self.hourly()
        hourly["wind_speed_10m"][1] = None
        hourly["snowfall"][2] = -1
        self.assertIsNone(weather_at(hourly, 5400)["windMph"])
        self.assertIsNone(weather_at(hourly, 5400)["snowInHour"])

    @patch("planner.providers.request_json")
    def test_batch_checks_units_and_multiple_location_shape(self, fetch):
        point = {"latitude": 41.8, "longitude": -87.6}
        item = {"hourly": self.hourly(), "hourly_units": {"time": "unixtime", "wind_speed_10m": "mp/h",
                 "rain": "inch", "showers": "inch", "snowfall": "inch"}}
        fetch.return_value = item
        result = _forecast_batch([point])
        self.assertEqual(len(result), 1)
        item["hourly_units"]["snowfall"] = "cm"
        with self.assertRaises(ProviderError):
            _forecast_batch([point])

    @patch("planner.providers.requests.get", side_effect=requests.Timeout)
    def test_http_timeout_is_redacted(self, _get):
        with self.assertRaises(ProviderError) as error:
            request_json("https://example.org", {"key": "private-value"})
        self.assertEqual(error.exception.status, 504)
        self.assertNotIn("private-value", str(error.exception))

    def test_route_normalization_requires_real_progress_and_deduplicates(self):
        route = {"legs": [{"points": [{"latitude": 40, "longitude": -85}, {"latitude": 41, "longitude": -84}]}],
                 "summary": {"lengthInMeters": 100000, "travelTimeInSeconds": 6000},
                 "progress": [{"pointIndex": 0, "distanceInMeters": 0, "travelTimeInSeconds": 0},
                              {"pointIndex": 1, "distanceInMeters": 100000, "travelTimeInSeconds": 6000}]}
        self.assertEqual(len(normalize_routes({"routes": [route, route]})), 1)
        del route["progress"]
        with self.assertRaises(ProviderError):
            normalize_routes({"routes": [route]})

    @patch("planner.providers.time.monotonic")
    def test_outbound_budget_enforces_minute_and_weighted_daily_limits(self, clock):
        clock.return_value = 100
        budget = OutboundBudget(per_minute=2, per_day=4)
        budget.reserve(2)
        budget.reserve()
        with self.assertRaises(ProviderError) as minute_error:
            budget.reserve()
        self.assertEqual(minute_error.exception.status, 429)
        clock.return_value = 161
        budget.reserve()
        with self.assertRaises(ProviderError):
            budget.reserve()
        clock.return_value = 86562
        budget.reserve(4)
