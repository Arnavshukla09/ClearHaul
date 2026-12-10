from datetime import datetime, timedelta, timezone

from .domain import analyze_route, classify_weather, corridor_grid, recommend_routes, sample_route
from .example import CHICAGO, DETROIT, example_forecasts, example_routes
from .providers import ProviderError, get_forecasts, get_routes, point_key, weather_at


def build_plan(data):
    generated = datetime.now(timezone.utc)
    base = generated.replace(minute=0, second=0, microsecond=0)
    departure = data["departureAt"]
    origin, destination = data["origin"], data["destination"]
    warnings = []
    if data["mode"] == "example":
        origin, destination = CHICAGO, DETROIT
        routes = example_routes()
        warnings.append("Example trip: route geometry, travel times and weather are synthetic. This is not a live navigation forecast.")
    else:
        routes = get_routes(origin, destination, departure)
        if len(routes) < 3:
            warnings.append(f"The routing provider returned {len(routes)} distinct route{'s' if len(routes) != 1 else ''}; no extra alternatives were fabricated.")
    try:
        sampled = [sample_route(route, data["spacingMiles"], departure) for route in routes]
    except (KeyError, TypeError, ValueError) as error:
        raise ProviderError("provider_data", "The routing provider returned inconsistent timing or geometry data. Please try another trip.") from error
    checkpoints = [point for route_points in sampled for point in route_points]
    unique_count = len({point_key(point) for point in checkpoints})
    if unique_count > 284:
        raise ProviderError("trip_limit", "This trip needs too many checkpoints. Choose 25 or 50 miles, or plan a shorter trip.", 422)
    corridor_points, grid_miles = corridor_grid(routes, max_points=min(100, 300 - unique_count))
    all_points = checkpoints + corridor_points
    forecast_warning = None
    if data["mode"] == "example":
        forecasts = example_forecasts(all_points, base)
    else:
        try:
            forecasts = get_forecasts(all_points)
        except ProviderError as error:
            forecasts = {}
            forecast_warning = str(error)
            warnings.append("Forecasts are unavailable, so no route is recommended. Retry the trip to request weather again.")
    analyzed = []
    for route, points in zip(routes, sampled):
        for point in points:
            eta = datetime.fromisoformat(point["eta"])
            point.update(weather_at(forecasts.get(point_key(point)), eta))
            point["risk"], point["reasons"] = classify_weather(
                point["windMph"], point["rainInHour"], point["snowInHour"], data["loadLb"]
            )
        analyzed.append(analyze_route(route, points))
    recommended_id, recommendation_reason = recommend_routes(analyzed)
    for point in corridor_points:
        hourly = forecasts.get(point_key(point))
        risks = []
        for hour in range(49):
            weather = weather_at(hourly, base + timedelta(hours=hour))
            risk, _ = classify_weather(weather["windMph"], weather["rainInHour"], weather["snowInHour"], data["loadLb"])
            risks.append(risk)
        point["risks"] = risks
    return {
        "mode": data["mode"], "generatedAt": generated.isoformat(),
        "origin": origin, "destination": destination, "departureAt": departure.isoformat(),
        "loadLb": data["loadLb"], "spacingMiles": data["spacingMiles"],
        "recommendedRouteId": recommended_id, "recommendationReason": recommendation_reason,
        "warnings": warnings,
        "providers": {"routing": "Synthetic example" if data["mode"] == "example" else "TomTom truck routing",
                      "weather": "Synthetic example" if data["mode"] == "example" else "Open-Meteo"},
        "routes": analyzed,
        "corridor": {"baseAt": base.isoformat(), "stepHours": 1, "frameCount": 49,
                     "gridMiles": grid_miles, "points": corridor_points, "warning": forecast_warning},
    }
