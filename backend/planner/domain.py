from bisect import bisect_left, bisect_right
from datetime import datetime, timedelta, timezone
from math import atan2, ceil, cos, hypot, isfinite, radians, sin, sqrt
from typing import TypedDict


class RouteProgress(TypedDict):
    distanceMeters: float
    travelTimeSeconds: float
    pointIndex: int


class NormalizedRoute(TypedDict):
    id: str
    name: str
    coordinates: list[list[float]]
    progress: list[RouteProgress]
    distanceMeters: float
    durationSeconds: float


class Checkpoint(TypedDict):
    id: str
    latitude: float
    longitude: float
    distanceMiles: float
    eta: str
    forecastAt: str | None
    windMph: float | None
    rainInHour: float | None
    snowInHour: float | None
    risk: int | None
    reasons: list[str]


class RouteSegment(TypedDict):
    coordinates: list[list[float]]
    risk: int | None
    miles: float


class AnalyzedRoute(TypedDict):
    id: str
    name: str
    coordinates: list[list[float]]
    distanceMiles: float
    durationSeconds: float
    arrivalAt: str
    checkpoints: list[Checkpoint]
    segments: list[RouteSegment]
    exposureMiles: dict[str, float]
    averageRisk: float | None
    eligible: bool
    status: str
    reason: str


class CorridorPoint(TypedDict):
    latitude: float
    longitude: float

METERS_PER_MILE = 1609.344
EARTH_RADIUS_METERS = 6371008.8
RISK_NAMES = ("Low", "Moderate", "High", "Severe", "No Travel")
EXPOSURE_KEYS = ("low", "moderate", "high", "severe", "noTravel")


def _nonnegative(value):
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and isfinite(value)
        and value >= 0
    )


def classify_weather(
    wind_mph: float | None, rain_in_hour: float | None, snow_in_hour: float | None, load_lb: float
) -> tuple[int | None, list[str]]:
    values = (wind_mph, rain_in_hour, snow_in_hour, load_lb)
    if not all(_nonnegative(value) for value in values):
        reasons = []
        if wind_mph is not None and _nonnegative(wind_mph):
            if wind_mph >= 55:
                reasons.append(f"Wind {wind_mph:g} mph: No Travel.")
            elif 45 <= wind_mph < 55 and _nonnegative(load_lb) and load_lb > 30000:
                reasons.append("Wind of 45–<55 mph with a load over 30,000 lb: No Travel.")
        if rain_in_hour is not None and _nonnegative(rain_in_hour) and rain_in_hour > 1:
            reasons.append(f"Rain {rain_in_hour:g} in/hr: No Travel.")
        if snow_in_hour is not None and _nonnegative(snow_in_hour) and snow_in_hour > 3:
            reasons.append(f"Snow {snow_in_hour:g} in/hr: No Travel.")
        if reasons:
            return 4, [*reasons, "Other weather or load values are unavailable; this known hazard still blocks travel."]
        return None, ["Complete, valid weather and load values are required."]
    if wind_mph is None or rain_in_hour is None or snow_in_hour is None:
        return None, ["Complete, valid weather values are required."]

    wind_risk = sum(wind_mph >= threshold for threshold in (25, 35, 45, 55))
    rain_risk = (
        4 if rain_in_hour > 1 else sum(rain_in_hour >= t for t in (0.1, 0.25, 0.5))
    )
    snow_risk = (
        4 if snow_in_hour > 3 else sum(snow_in_hour >= t for t in (0.5, 1, 2))
    )
    load_risk = 0
    load_reason = None
    if 45 <= wind_mph < 55 and load_lb > 30000:
        load_risk = 4
        load_reason = "Wind of 45–<55 mph with a load over 30,000 lb: No Travel."
    elif 35 <= wind_mph < 45 and load_lb > 40000:
        load_risk = 3
        load_reason = "Wind of 35–<45 mph with a load over 40,000 lb: Severe."

    risk = max(wind_risk, rain_risk, snow_risk, load_risk)
    reasons = []
    if wind_risk == risk:
        reasons.append(f"Wind {wind_mph:g} mph: {RISK_NAMES[wind_risk]}.")
    if rain_risk == risk:
        reasons.append(f"Rain {rain_in_hour:g} in/hr: {RISK_NAMES[rain_risk]}.")
    if snow_risk == risk:
        reasons.append(f"Snow {snow_in_hour:g} in/hr: {RISK_NAMES[snow_risk]}.")
    if load_reason and load_risk == risk:
        reasons.append(load_reason)
    return risk, reasons


def _distance_meters(first: list[float], second: list[float]) -> float:
    lon1, lat1 = map(radians, first)
    lon2, lat2 = map(radians, second)
    a = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin((lon2 - lon1) / 2) ** 2
    return 2 * EARTH_RADIUS_METERS * atan2(sqrt(a), sqrt(max(0, 1 - a)))


def _coordinates(route: NormalizedRoute) -> list[list[float]]:
    coordinates = route["coordinates"]
    if not coordinates:
        raise ValueError("Route geometry is empty.")
    for point in coordinates:
        if (
            len(point) != 2
            or not all(isinstance(v, (int, float)) and isfinite(v) for v in point)
            or not -180 <= point[0] <= 180
            or not -90 <= point[1] <= 90
        ):
            raise ValueError("Route geometry contains invalid coordinates.")
    return coordinates


def _route_measure(
    route: NormalizedRoute,
) -> tuple[list[list[float]], list[float], list[tuple[float, float]]]:
    coordinates = _coordinates(route)
    distance = route["distanceMeters"]
    duration = route["durationSeconds"]
    if not _nonnegative(distance) or not _nonnegative(duration):
        raise ValueError("Route distance and duration must be finite and nonnegative.")
    geometric = [0.0]
    for first, second in zip(coordinates, coordinates[1:]):
        geometric.append(geometric[-1] + _distance_meters(first, second))
    if distance == 0:
        return coordinates, [0.0] * len(coordinates), [(0.0, 0.0)]
    if len(coordinates) < 2 or geometric[-1] == 0:
        raise ValueError("A positive-distance route needs a nonzero geometry.")

    progress = route["progress"]
    if len(progress) < 2:
        raise ValueError("Route timing progress must cover the full geometry.")
    if (
        progress[0]["pointIndex"] != 0
        or progress[-1]["pointIndex"] != len(coordinates) - 1
        or abs(progress[0]["distanceMeters"]) > 0.01
        or abs(progress[0]["travelTimeSeconds"]) > 0.01
        or abs(progress[-1]["distanceMeters"] - distance) > 1
        or abs(progress[-1]["travelTimeSeconds"] - duration) > 1
    ):
        raise ValueError("Route timing progress does not match the route endpoints.")

    measured = [0.0] * len(coordinates)
    for start, end in zip(progress, progress[1:]):
        start_index, end_index = start["pointIndex"], end["pointIndex"]
        if (
            not isinstance(start_index, int)
            or not isinstance(end_index, int)
            or not 0 <= start_index < end_index < len(coordinates)
            or not all(
                _nonnegative(mark[key])
                for mark in (start, end)
                for key in ("distanceMeters", "travelTimeSeconds")
            )
            or end["distanceMeters"] < start["distanceMeters"]
            or end["travelTimeSeconds"] < start["travelTimeSeconds"]
        ):
            raise ValueError("Route timing progress must be finite and monotonic.")
        geometric_span = geometric[end_index] - geometric[start_index]
        route_span = end["distanceMeters"] - start["distanceMeters"]
        if geometric_span == 0 and route_span > 0:
            raise ValueError("Route progress assigns distance to an empty geometry.")
        for index in range(start_index, end_index + 1):
            fraction = (
                (geometric[index] - geometric[start_index]) / geometric_span
                if geometric_span
                else 0
            )
            measured[index] = start["distanceMeters"] + route_span * fraction
    timing = [(mark["distanceMeters"], mark["travelTimeSeconds"]) for mark in progress]
    return coordinates, measured, timing


def _interpolate(distance, distances, values):
    if distance <= distances[0]:
        return values[0]
    if distance >= distances[-1]:
        return values[-1]
    right = bisect_right(distances, distance)
    left = right - 1
    fraction = (distance - distances[left]) / (distances[right] - distances[left])
    if isinstance(values[left], (list, tuple)):
        return [a + (b - a) * fraction for a, b in zip(values[left], values[right])]
    return values[left] + (values[right] - values[left]) * fraction


def sample_route(route: NormalizedRoute, spacing_miles: int, departure: datetime) -> list[Checkpoint]:
    if spacing_miles not in (10, 25, 50):
        raise ValueError("Checkpoint spacing must be 10, 25, or 50 miles.")
    if not isinstance(departure, datetime) or departure.utcoffset() is None:
        raise ValueError("Departure must include a timezone.")
    coordinates, distances, timing = _route_measure(route)
    total = route["distanceMeters"]
    spacing = spacing_miles * METERS_PER_MILE
    samples = [index * spacing for index in range(ceil(total / spacing))]
    samples.append(total)
    time_distances = [mark[0] for mark in timing]
    times = [mark[1] for mark in timing]
    departure = departure.astimezone(timezone.utc)
    checkpoints: list[Checkpoint] = []
    for index, distance in enumerate(samples):
        longitude, latitude = _interpolate(distance, distances, coordinates)
        seconds = _interpolate(distance, time_distances, times)
        checkpoints.append(
            {
                "id": f"{route['id']}-cp-{index}",
                "latitude": latitude,
                "longitude": longitude,
                "distanceMiles": distance / METERS_PER_MILE,
                "eta": (departure + timedelta(seconds=seconds)).isoformat(),
                "forecastAt": None,
                "windMph": None,
                "rainInHour": None,
                "snowInHour": None,
                "risk": None,
                "reasons": ["Forecast not yet available."],
            }
        )
    return checkpoints


def _segment_geometry(
    start: Checkpoint, end: Checkpoint, coordinates: list[list[float]], measured: list[float]
) -> list[list[float]]:
    start_meters = start["distanceMiles"] * METERS_PER_MILE
    end_meters = end["distanceMiles"] * METERS_PER_MILE
    first = [start["longitude"], start["latitude"]]
    last = [end["longitude"], end["latitude"]]
    left = bisect_right(measured, start_meters + 1e-7)
    right = bisect_left(measured, end_meters - 1e-7)
    geometry = [first]
    for point in coordinates[left:right]:
        if list(point) != geometry[-1]:
            geometry.append(list(point))
    if last != geometry[-1]:
        geometry.append(last)
    if len(geometry) == 1:
        geometry.append(last)
    return geometry


def analyze_route(route: NormalizedRoute, checkpoints: list[Checkpoint]) -> AnalyzedRoute:
    coordinates, measured, _ = _route_measure(route)
    total_miles = route["distanceMeters"] / METERS_PER_MILE
    if not checkpoints:
        raise ValueError("Route analysis requires checkpoints.")
    if (
        abs(checkpoints[0]["distanceMiles"]) > 1e-6
        or abs(checkpoints[-1]["distanceMiles"] - total_miles) > 1e-6
    ):
        raise ValueError("Checkpoints must cover the complete route.")
    exposure = {key: 0.0 for key in (*EXPOSURE_KEYS, "unknown")}
    segments: list[RouteSegment] = []
    for start, end in zip(checkpoints, checkpoints[1:]):
        miles = end["distanceMiles"] - start["distanceMiles"]
        if miles < 0:
            raise ValueError("Checkpoint distances must be monotonic.")
        if miles == 0:
            continue
        risks = (start["risk"], end["risk"])
        risk = 4 if 4 in risks else (
            None if start["risk"] is None or end["risk"] is None else max(start["risk"], end["risk"])
        )
        key = "unknown" if risk is None else EXPOSURE_KEYS[risk]
        exposure[key] += miles
        segments.append(
            {
                "coordinates": _segment_geometry(start, end, coordinates, measured),
                "risk": risk,
                "miles": miles,
            }
        )

    blocked = any(point["risk"] == 4 for point in checkpoints)
    unknown = any(point["risk"] is None for point in checkpoints)
    average = None
    if not unknown and total_miles > 0:
        average = sum(exposure[key] * risk for risk, key in enumerate(EXPOSURE_KEYS)) / total_miles
    if blocked:
        status, reason = "blocked", "At least one checkpoint is No Travel."
    elif unknown:
        status, reason = "unknown", "Weather is unavailable for at least one checkpoint."
    elif total_miles == 0:
        status, reason = "unknown", "The route has no travel distance."
    else:
        status, reason = "eligible", "Complete forecast; no No Travel checkpoints."
    return {
        "id": route["id"],
        "name": route["name"],
        "coordinates": coordinates,
        "distanceMiles": total_miles,
        "durationSeconds": route["durationSeconds"],
        "arrivalAt": checkpoints[-1]["eta"],
        "checkpoints": checkpoints,
        "segments": segments,
        "exposureMiles": exposure,
        "averageRisk": average,
        "eligible": status == "eligible",
        "status": status,
        "reason": reason,
    }


def recommend_routes(routes: list[AnalyzedRoute]) -> tuple[str | None, str]:
    eligible = [route for route in routes if route["eligible"]]
    if not eligible:
        if not routes:
            return None, "No routes were returned."
        if all(route["status"] == "blocked" for route in routes):
            return None, "All routes include No Travel conditions. Change the departure or trip."
        return None, "No route has a complete forecast without No Travel conditions."

    def score(route: AnalyzedRoute) -> tuple[float, float, float, float]:
        return (
            route["exposureMiles"]["severe"],
            route["exposureMiles"]["high"],
            route["averageRisk"] if route["averageRisk"] is not None else float("inf"),
            route["durationSeconds"],
        )

    winner = min(eligible, key=score)
    if len(eligible) == 1:
        reason = f"{winner['name']} is the only route with a complete forecast and no No Travel checkpoints."
    else:
        ordered = sorted(eligible, key=score)
        first, second = score(ordered[0]), score(ordered[1])
        labels = ("fewest Severe miles", "fewest High miles", "lowest distance-weighted risk", "shortest travel time")
        decision = next((label for i, label in enumerate(labels) if first[i] < second[i]), None)
        reason = (
            f"{winner['name']} has the {decision}, using Severe miles, High miles, average risk, then travel time."
            if decision
            else f"{winner['name']} ties on exposure, average risk and travel time; provider order breaks the tie."
        )
    return winner["id"], reason


def _point_segment_distance(
    point: tuple[float, float], start: tuple[float, float], end: tuple[float, float]
) -> float:
    dx, dy = end[0] - start[0], end[1] - start[1]
    length_squared = dx * dx + dy * dy
    fraction = (
        max(0, min(1, ((point[0] - start[0]) * dx + (point[1] - start[1]) * dy) / length_squared))
        if length_squared
        else 0
    )
    return hypot(point[0] - start[0] - fraction * dx, point[1] - start[1] - fraction * dy)


def corridor_grid(routes: list[NormalizedRoute], max_points: int = 100) -> tuple[list[CorridorPoint], float]:
    if not isinstance(max_points, int) or max_points < 1:
        raise ValueError("The corridor sample budget must be positive.")
    geometries = [_coordinates(route) for route in routes]
    coordinates = [point for geometry in geometries for point in geometry]
    if not coordinates:
        return [], 25.0
    latitude_origin = sum(point[1] for point in coordinates) / len(coordinates)
    longitude_origin = coordinates[0][0]
    x_scale = 69.0934 * max(0.05, cos(radians(latitude_origin)))
    y_scale = 69.0934

    def project(point: list[float]) -> tuple[float, float]:
        return ((point[0] - longitude_origin) * x_scale, (point[1] - latitude_origin) * y_scale)

    projected = [[project(point) for point in geometry] for geometry in geometries]
    segments = [pair for geometry in projected for pair in zip(geometry, geometry[1:])]
    if not segments:
        segments = [(projected[0][0], projected[0][0])]
    all_points = [point for geometry in projected for point in geometry]
    min_x, max_x = min(p[0] for p in all_points) - 25, max(p[0] for p in all_points) + 25
    min_y, max_y = min(p[1] for p in all_points) - 25, max(p[1] for p in all_points) + 25
    grid_miles = 25.0
    while True:
        columns = max(1, ceil((max_x - min_x) / grid_miles))
        rows = max(1, ceil((max_y - min_y) / grid_miles))
        if columns * rows > max(5000, max_points * 100):
            grid_miles *= 1.5
            continue
        points: list[CorridorPoint] = []
        for row in range(rows):
            y = min_y + (row + 0.5) * (max_y - min_y) / rows
            row_segments = [
                (start, end) for start, end in segments
                if min(start[1], end[1]) - 25 <= y <= max(start[1], end[1]) + 25
            ]
            for column in range(columns):
                x = min_x + (column + 0.5) * (max_x - min_x) / columns
                if any(
                    min(start[0], end[0]) - 25 <= x <= max(start[0], end[0]) + 25
                    and _point_segment_distance((x, y), start, end) <= 25
                    for start, end in row_segments
                ):
                    points.append({"latitude": latitude_origin + y / y_scale, "longitude": longitude_origin + x / x_scale})
        if len(points) <= max_points:
            if not points:
                point = coordinates[len(coordinates) // 2]
                points = [{"latitude": point[1], "longitude": point[0]}]
            return points, grid_miles
        grid_miles *= 1.5
