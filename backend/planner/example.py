import math

from .providers import point_key

CHICAGO = {"id": "example-chicago", "label": "Chicago, IL", "latitude": 41.8781, "longitude": -87.6298}
DETROIT = {"id": "example-detroit", "label": "Detroit, MI", "latitude": 42.3314, "longitude": -83.0458}


def _distance(a, b):
    lat1, lat2 = math.radians(a[1]), math.radians(b[1])
    dlat, dlon = lat2 - lat1, math.radians(b[0] - a[0])
    return 6_371_000 * 2 * math.asin(min(1, math.sqrt(
        math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    )))


def example_routes():
    corridors = [
        ("I-94 · Kalamazoo", [
            [-87.6298, 41.8781], [-87.58, 41.79], [-87.43, 41.59], [-87.03, 41.60],
            [-86.77, 41.96], [-86.45, 42.11], [-86.11, 42.19], [-85.59, 42.26],
            [-85.18, 42.27], [-84.98, 42.26], [-84.42, 42.25], [-83.74, 42.25],
            [-83.48, 42.23], [-83.26, 42.25], [-83.0458, 42.3314],
        ]),
        ("I-80 / I-75 · Toledo", [
            [-87.6298, 41.8781], [-87.58, 41.79], [-87.43, 41.59], [-87.22, 41.57],
            [-86.88, 41.58], [-86.49, 41.64], [-86.25, 41.73], [-85.96, 41.73],
            [-85.57, 41.70], [-85.0, 41.70], [-84.58, 41.62], [-84.05, 41.58],
            [-83.62, 41.60], [-83.56, 41.81], [-83.42, 41.99], [-83.22, 42.14],
            [-83.0458, 42.3314],
        ]),
        ("US-30 / I-75 · Fort Wayne", [
            [-87.6298, 41.8781], [-87.58, 41.79], [-87.46, 41.57], [-87.36, 41.43],
            [-86.99, 41.45], [-86.70, 41.44], [-86.29, 41.34], [-85.85, 41.26],
            [-85.45, 41.22], [-85.14, 41.15], [-84.81, 41.31], [-84.36, 41.40],
            [-83.92, 41.48], [-83.62, 41.60], [-83.56, 41.81], [-83.42, 41.99],
            [-83.22, 42.14], [-83.0458, 42.3314],
        ]),
    ]
    result = []
    for index, (name, anchors) in enumerate(corridors):
        coordinates = [anchors[0]]
        for start, end in zip(anchors, anchors[1:]):
            steps = max(1, math.ceil(_distance(start, end) / 6000))
            coordinates.extend([
                start[0] + (end[0] - start[0]) * step / steps,
                start[1] + (end[1] - start[1]) * step / steps,
            ] for step in range(1, steps + 1))
        distance, duration = 0.0, 0.0
        progress = [{"pointIndex": 0, "distanceMeters": 0, "travelTimeSeconds": 0}]
        for position, (start, end) in enumerate(zip(coordinates, coordinates[1:]), 1):
            segment = _distance(start, end)
            speed_mph = 42 if position < 4 or position > len(coordinates) - 4 else (60 if index != 2 else 51)
            distance += segment
            duration += segment / (speed_mph * 0.44704)
            progress.append({"pointIndex": position, "distanceMeters": distance, "travelTimeSeconds": duration})
        result.append({
            "id": f"route-{index + 1}", "name": name, "coordinates": coordinates,
            "progress": progress, "distanceMeters": distance, "durationSeconds": duration,
        })
    return result


def example_forecasts(points, base):
    result = {}
    times = [int(base.timestamp()) + hour * 3600 for hour in range(80)]
    for point in points:
        latitude, longitude = point["latitude"], point["longitude"]
        north = math.exp(-((latitude - 42.25) / 0.21) ** 2 - ((longitude + 85.25) / 1.1) ** 2)
        central = math.exp(-((latitude - 41.67) / 0.18) ** 2 - ((longitude + 84.75) / 0.8) ** 2)
        wind, rain, snow = [], [], []
        for hour in range(len(times)):
            pulse = 0.68 + 0.32 * math.cos((hour - 4) / 7)
            wind.append(14 + 37 * north * pulse + 17 * central * pulse)
            rain.append(0.02 + 0.32 * central * pulse)
            snow.append(0.02 + 0.7 * north * pulse)
        result[point_key(point)] = {
            "time": times, "wind_speed_10m": wind, "rain": rain,
            "showers": [0.0] * len(times), "snowfall": snow,
        }
    return result
