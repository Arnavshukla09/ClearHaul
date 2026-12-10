import bisect
import math
import threading
import time
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import requests
from django.conf import settings
from django.core.cache import cache


class ProviderError(Exception):
    def __init__(self, code, message, status=502):
        super().__init__(message)
        self.code = code
        self.status = status


class OutboundBudget:
    def __init__(self, per_minute, per_day):
        self.per_minute = per_minute
        self.per_day = per_day
        self.events = deque()
        self.lock = threading.Lock()

    def reserve(self, units=1):
        now = time.monotonic()
        with self.lock:
            while self.events and self.events[0][0] <= now - 86400:
                self.events.popleft()
            minute_count = sum(timestamp > now - 60 for timestamp, _ in self.events)
            day_units = sum(weight for _, weight in self.events)
            if minute_count >= self.per_minute or day_units + units > self.per_day:
                raise ProviderError("local_provider_limit", "The app's free-usage request limit was reached. Please wait before trying again.", 429)
            self.events.append((now, units))


TOMTOM_BUDGET = OutboundBudget(
    per_minute=settings.TOMTOM_REQUESTS_PER_MINUTE,
    per_day=settings.TOMTOM_REQUESTS_PER_DAY,
)
WEATHER_BUDGET = OutboundBudget(per_minute=6, per_day=1000)


def request_json(url, params, units=1):
    if url.startswith("https://api.tomtom.com/"):
        TOMTOM_BUDGET.reserve()
    elif url.startswith("https://api.open-meteo.com/"):
        WEATHER_BUDGET.reserve(units=units)
    try:
        response = requests.get(url, params=params, timeout=(4, 18))
        response.raise_for_status()
        return response.json()
    except requests.Timeout as error:
        raise ProviderError("provider_timeout", "The data provider took too long. Please try again.", 504) from error
    except requests.RequestException as error:
        code = getattr(getattr(error, "response", None), "status_code", None)
        if code == 429:
            raise ProviderError("provider_limit", "The data provider's request limit was reached. Please try later.", 503) from error
        raise ProviderError("provider_unavailable", "The data provider is unavailable. Please try again.") from error
    except ValueError as error:
        raise ProviderError("provider_data", "The data provider returned an unreadable response.") from error


def require_routing_key():
    if not settings.TOMTOM_API_KEY:
        raise ProviderError(
            "routing_not_configured",
            "Live routing is not configured yet. Use the labelled example trip or add a TomTom API key.",
            503,
        )


def find_places(query):
    require_routing_key()
    key = f"places:{query.casefold()}"
    cached = cache.get(key)
    if cached is not None:
        return cached
    data = request_json(
        "https://api.tomtom.com/search/2/geocode/" + requests.utils.quote(query, safe="") + ".json",
        {"key": settings.TOMTOM_API_KEY, "limit": 5, "countrySet": "US,CA", "language": "en-US"},
    )
    try:
        places = [
            {
                "id": item["id"],
                "label": item["address"]["freeformAddress"],
                "latitude": item["position"]["lat"],
                "longitude": item["position"]["lon"],
            }
            for item in data["results"]
        ]
    except (AttributeError, KeyError, TypeError) as error:
        raise ProviderError("provider_data", "The geocoding provider returned incomplete places.") from error
    cache.set(key, places, 3600)
    return places


def get_routes(origin, destination, departure):
    require_routing_key()
    coordinates = f"{origin['latitude']},{origin['longitude']}:{destination['latitude']},{destination['longitude']}"
    params = {
        "key": settings.TOMTOM_API_KEY,
        "travelMode": "truck",
        "maxAlternatives": 2,
        "alternativeType": "anyRoute",
        "departAt": departure.isoformat(),
        "traffic": "true",
        "routeRepresentation": "polyline",
        "extendedRouteRepresentation": ["distance", "travelTime"],
    }
    key = f"routes:{coordinates}:{departure.isoformat()}"
    cached = cache.get(key)
    if cached is not None:
        return cached
    data = request_json(f"https://api.tomtom.com/routing/1/calculateRoute/{coordinates}/json", params)
    routes = normalize_routes(data)
    cache.set(key, routes, 300)
    return routes


def normalize_routes(data):
    routes, seen = [], set()
    try:
        if not isinstance(data, dict):
            raise ValueError("Invalid routing response")
        raw_routes = data.get("routes", [])
        for item in raw_routes[:3]:
            coordinates = []
            for leg in item["legs"]:
                points = [[point["longitude"], point["latitude"]] for point in leg["points"]]
                coordinates.extend(points[1:] if coordinates and points and coordinates[-1] == points[0] else points)
            fingerprint = tuple((round(lon, 5), round(lat, 5)) for lon, lat in coordinates)
            if fingerprint in seen or len(coordinates) < 2:
                continue
            seen.add(fingerprint)
            summary = item["summary"]
            progress = [
                {
                    "distanceMeters": point["distanceInMeters"],
                    "travelTimeSeconds": point["travelTimeInSeconds"],
                    "pointIndex": point["pointIndex"],
                }
                for point in item["progress"]
            ]
            if len(progress) < 2 or summary["lengthInMeters"] <= 0 or summary["travelTimeInSeconds"] <= 0:
                raise ValueError("Invalid route progress")
            routes.append({
                "id": f"route-{len(routes) + 1}",
                "name": f"Route {len(routes) + 1}",
                "coordinates": coordinates,
                "progress": progress,
                "distanceMeters": summary["lengthInMeters"],
                "durationSeconds": summary["travelTimeInSeconds"],
            })
    except (AttributeError, KeyError, TypeError, ValueError) as error:
        raise ProviderError("provider_data", "The routing provider returned incomplete geometry or timing data.") from error
    if not routes:
        raise ProviderError("no_routes", "No truck routes were found between these places. Try nearby cities.", 422)
    return routes


def point_key(point):
    return round(point["latitude"], 4), round(point["longitude"], 4)


def get_forecasts(points):
    unique = {point_key(point): point for point in points}
    if len(unique) > 300:
        raise ProviderError("trip_limit", "This trip exceeds the forecast sample limit. Choose a wider checkpoint interval or a shorter trip.", 422)
    hour = int(datetime.now(timezone.utc).timestamp() // 3600)
    cached, missing = {}, []
    for key, point in unique.items():
        value = cache.get(f"weather:{hour}:{key}")
        if value is None:
            missing.append(point)
        else:
            cached[key] = value
    batches = [missing[index:index + 50] for index in range(0, len(missing), 50)]
    if batches:
        with ThreadPoolExecutor(max_workers=3) as pool:
            for result in pool.map(_forecast_batch, batches):
                for key, value in result.items():
                    cache.set(f"weather:{hour}:{key}", value, 900)
                    cached[key] = value
    return cached


def _forecast_batch(points):
    data = request_json("https://api.open-meteo.com/v1/forecast", {
        "latitude": ",".join(str(point["latitude"]) for point in points),
        "longitude": ",".join(str(point["longitude"]) for point in points),
        "hourly": "wind_speed_10m,rain,showers,snowfall",
        "wind_speed_unit": "mph",
        "precipitation_unit": "inch",
        "timeformat": "unixtime",
        "timezone": "GMT",
        "forecast_days": 7,
    }, units=len(points))
    items = data if isinstance(data, list) else [data]
    if len(items) != len(points):
        raise ProviderError("forecast_data", "The weather provider returned incomplete location coverage.")
    result = {}
    for point, item in zip(points, items):
        try:
            units = item["hourly_units"]
            if units["wind_speed_10m"] not in ("mp/h", "mph") or any(
                units[name] != "inch" for name in ("rain", "showers", "snowfall")
            ) or units["time"] != "unixtime":
                raise ValueError("Unexpected weather units")
            hourly = item["hourly"]
            times = hourly["time"]
            count = len(times)
            if count < 2 or any(len(hourly[name]) != count for name in ("wind_speed_10m", "rain", "showers", "snowfall")):
                raise ValueError("Mismatched weather arrays")
            if any(not _valid_number(value) for value in times) or any(
                right - left != 3600 for left, right in zip(times, times[1:])
            ):
                raise ValueError("Invalid hourly timeline")
            result[point_key(point)] = hourly
        except (KeyError, TypeError, ValueError) as error:
            raise ProviderError("forecast_data", "The weather provider returned incompatible forecast data.") from error
    return result


def _valid_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) and value >= 0


def weather_at(hourly, at):
    if hourly is None:
        return {"windMph": None, "rainInHour": None, "snowInHour": None, "forecastAt": None}
    instant = at.timestamp() if isinstance(at, datetime) else at
    times = hourly["time"]
    index = bisect.bisect_left(times, instant)
    if index >= len(times) or instant < times[0]:
        return weather_at(None, at)
    wind = hourly["wind_speed_10m"][index]
    if index > 0 and times[index] != instant:
        before = hourly["wind_speed_10m"][index - 1]
        if _valid_number(before) and _valid_number(wind):
            fraction = (instant - times[index - 1]) / (times[index] - times[index - 1])
            wind = before + (wind - before) * fraction
        else:
            wind = None
    rain, showers, snow = (hourly[name][index] for name in ("rain", "showers", "snowfall"))
    return {
        "windMph": wind if _valid_number(wind) else None,
        "rainInHour": rain + showers if _valid_number(rain) and _valid_number(showers) else None,
        "snowInHour": snow if _valid_number(snow) else None,
        "forecastAt": datetime.fromtimestamp(times[index], timezone.utc).isoformat(),
    }
