# ClearHaul implementation contract

One Django API, root paths `/api/health`, `/api/places?q=...`, `/api/plan`. JSON camelCase. Errors `{error: {code: string, message: string, fields?: object}}`. No database or auth. GET health reports `{status: 'ok', routingConfigured: boolean}` without secrets.

Place: `{id: string, label: string, latitude: number, longitude: number}`.
GET places returns `{places: Place[]}`. POST plan input `{origin: Place, destination: Place, departureAt: ISO8601-with-offset, loadLb: number, spacingMiles: 10|25|50, mode: 'live'|'example'}`. Example is explicitly synthetic, no silent fallback. All plans validate dates/coordinates/load (0..100000) and known spacing. Same points invalid. Forecast departures within 48h of now. `example` allows deterministic lane only, documented in response.

POST plan response:
```
{
  mode: 'live'|'example', generatedAt: ISO,
  origin: Place, destination: Place, departureAt: ISO, loadLb: number, spacingMiles: number,
  recommendedRouteId: string|null, recommendationReason: string,
  warnings: string[], providers: {routing: string, weather: string},
  routes: Route[],
  corridor: {baseAt: ISO, stepHours: 1, frameCount: 49, gridMiles: number,
    points: {latitude: number, longitude: number, risks: (number|null)[]}[],
    warning: string|null}
}
```
Route: `{id: string, name: string, coordinates: [longitude, latitude][], distanceMiles: number, durationSeconds: number, arrivalAt: ISO, checkpoints: Checkpoint[], segments: {coordinates: [number,number][], risk: number|null, miles: number}[], exposureMiles: {low:number,moderate:number,high:number,severe:number,noTravel:number,unknown:number}, averageRisk: number|null, eligible: boolean, status: 'eligible'|'blocked'|'unknown', reason: string}`.
Checkpoint: `{id:string,latitude:number,longitude:number,distanceMiles:number,eta:ISO,forecastAt:ISO|null,windMph:number|null,rainInHour:number|null,snowInHour:number|null,risk:number|null,reasons:string[]}`.
Risk 0 low, 1 moderate, 2 high, 3 severe, 4 no travel, null unknown. Preserve full numeric precision in domain; round for display only.

Backend domain interface (owned by domain implementer):
`classify_weather(wind_mph, rain_in_hour, snow_in_hour, load_lb) -> (risk:int|None, reasons:list[str])`.
`sample_route(route: NormalizedRoute, spacing_miles: int, departure: datetime) -> list[dict]` checkpoint keys as contract; blank weather initially. NormalizedRoute is a dict `{id,name,coordinates,progress:[{distanceMeters,travelTimeSeconds,pointIndex}],distanceMeters,durationSeconds}`.
`corridor_grid(routes, max_points=100) -> (points:list[dict latitude/longitude], grid_miles:float)`; approximate 25-mile corridor; bounded iteration.
`analyze_route(route, checkpoints) -> Route` with segmented geometry/exposure.
`recommend_routes(routes) -> (id|None, reason:str)` exact published order after eligibility gate.

Backend integration implementer owns Django project, views/serializers/URLs, provider HTTP/weather normalization, endpoint tests. Domain implementer owns backend/planner/domain.py and backend/planner/test_domain.py only. Root owns deployment/config/docs. Frontend implementer owns frontend/ only and consumes this contract.

Tests must exercise thresholds, load overrides, exact ranking, unequal-speed ETA, final partial interval, forecast time/units, missing values, provider failures and fewer alternatives. Signed credentials never appear in responses, logs or fixtures. No generic provider framework.
