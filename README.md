# ClearHaul

A weather-aware truck trip planner. Compare route alternatives by the conditions the truck is expected to encounter, inspect the reason behind a recommendation, and explore the surrounding forecast on a map.

React, TypeScript, Material UI, and MapLibre form the frontend. Django and Django REST Framework handle routing, forecast normalization, risk classification, and recommendation. The application is stateless: no accounts, database, or saved trips.

## What it does

- Accepts origin, destination, a departure with an explicit US timezone, cargo load in pounds, and a 10/25/50-mile checkpoint interval.
- Requests up to three distinct TomTom truck routes, retaining honest results when fewer alternatives exist.
- Matches Open-Meteo forecasts to each checkpoint's estimated arrival time.
- Compares distance in each risk category and explains the selected route.
- Links route choices, risk-colored map segments, checkpoints, and an accessible checkpoint table.
- Provides a sampled corridor heatmap with 49 hourly frames from +0 through +48 hours. The slider updates locally without another provider request.
- Includes a clearly labelled synthetic Chicago-to-Detroit example. It never substitutes for a failed live request.

## Run locally

Use Python 3.12 and Node.js 22.12+ or 24+. Run commands from the repository root unless indicated otherwise.

### Windows PowerShell

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
Copy-Item .env.example .env
npm ci --prefix frontend
```

Edit `.env` as described below. Start the API:

```powershell
.\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000
```

In a second terminal, start the frontend:

```powershell
npm run dev --prefix frontend
```

### macOS / Linux

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
cp .env.example .env
npm ci --prefix frontend
.venv/bin/python manage.py runserver 127.0.0.1:8000
```

In a second terminal:

```bash
npm run dev --prefix frontend
```

Open the local URL printed by Vite, normally `http://localhost:5173`. Vite proxies `/api` to Django. No migration step is needed.

### Configuration

| Variable | Purpose |
|---|---|
| `TOMTOM_API_KEY` | Server-only TomTom key for geocoding and truck routing. Without it, the labelled synthetic example remains available. |
| `DJANGO_SECRET_KEY` | Set a random secret for any hosted environment. The default is for local development only. |
| `DJANGO_DEBUG` | Defaults to `false`. Enable only for local development if needed. |
| `DJANGO_ALLOWED_HOSTS` | Optional comma-separated additional hostnames. Localhost and `.vercel.app` are already configured. |
| `TOMTOM_REQUESTS_PER_MINUTE` | Local outbound limit; default and maximum are 6. |
| `TOMTOM_REQUESTS_PER_DAY` | Local outbound limit; default and maximum are 120. |

Keep `.env` out of Git. Provider credentials are read by Django and must never be placed in `VITE_*` variables or browser code. Open-Meteo and the OpenStreetMap basemap need no key in this prototype.

To serve the built frontend through Django, run `npm run build --prefix frontend`, then `python manage.py collectstatic --noinput` using the virtual environment. Django serves `/` and WhiteNoise serves the built `/assets/` files. The development server is for local use.

## How the decision works

### Checkpoints and forecast time

Checkpoints include both route ends and the final partial interval. Their ETAs use cumulative provider distance/time progress and interpolation, rather than a single assumed speed. Departure is restricted to the next 48 hours. The frontend rejects invalid or repeated daylight-saving local times; the API requires an explicit offset.

Forecasts use sustained 10-meter wind in mph, rain plus showers in inches, and snowfall in inches. Wind is interpolated between hourly values. Precipitation is the preceding-hour total: a checkpoint exactly on the hour uses that timestamp; a checkpoint after it uses the following interval. Missing, invalid, or out-of-horizon data stays **Unknown**, never zero.

### Risk thresholds

Continuous bands resolve shared endpoints conservatively. Full precision is used for classification; only display values are rounded.

| Condition | Low | Moderate | High | Severe | No travel |
|---|---|---|---|---|---|
| Wind, mph | `<25` | `25–<35` | `35–<45` | `45–<55` | `>=55` |
| Rain, in/hr | `<0.10` | `0.10–<0.25` | `0.25–<0.50` | `0.50–1.00` | `>1.00` |
| Snow, in/hr | `<0.5` | `0.5–<1.0` | `1.0–<2.0` | `2.0–3.0` | `>3.0` |

Wind of `45–<55 mph` with cargo **over 30,000 lb** becomes No travel. Wind of `35–<45 mph` with cargo **over 40,000 lb** becomes Severe. Exact load endpoints do not satisfy “over.” The highest condition determines the checkpoint category. A known No travel hazard still blocks travel when another weather field is missing; otherwise incomplete inputs remain Unknown.

The cargo input drives these risk rules. It is not passed as gross vehicle weight to TomTom; this prototype does not collect vehicle dimensions or tare weight.

### Exposure and ranking

Each interval takes the worse risk of its endpoints; a known No travel endpoint takes precedence over Unknown. Exposure uses actual interval miles, including the final partial interval. This is a conservative estimate between sampled points.

Routes with any No travel checkpoint or incomplete weather cannot receive a recommendation. Eligible routes are ranked in this exact order:

1. Fewest Severe miles.
2. Fewest High miles.
3. Lowest distance-weighted ordinal risk.
4. Shortest travel time.

Provider order breaks a complete tie. The ordinal score is a comparison measure, not an accident probability. If no route is eligible, the response explicitly gives no recommendation.

### Corridor view

The corridor approximates the area within 25 miles of the returned routes. A bounded grid includes off-route points and coarsens when needed; the UI shows its resolution. At most 100 corridor points and 300 total unique weather locations are used. A trip needing more than 284 unique checkpoints is rejected with guidance to choose a wider interval or shorter trip.

The +0 frame is the planning instant truncated to the UTC hour. Moving the slider changes the corridor's common forecast time. It does **not** change checkpoint ETA risk; change departure and plan again for that. A heatmap is a sampled visual field, so checkpoint values and segment categories are the authoritative detail. Grey coverage is Unknown.

## Structure and API

```text
frontend/src/                 Form, comparison, map, forecast and checkpoint UI
backend/planner/domain.py    Pure sampling, classification, exposure and ranking
backend/planner/providers.py TomTom/Open-Meteo requests, normalization and cache
backend/planner/planning.py  Plan orchestration and synthetic example
backend/planner/test_*.py    Domain and API/provider contract tests
backend/clearhaul/           Django configuration and application entry point
```

`GET /api/health` reports API health and whether routing is configured, without returning secrets. `GET /api/places?q=...` resolves places in the US and Canada. `POST /api/plan` accepts a trip and returns routes, checkpoint conditions, exposure, recommendation, and corridor frames. See [API_CONTRACT.md](API_CONTRACT.md) for the JSON shapes.

## Verification

Local verification on December 10, 2026 passed **31 backend tests**, Ruff, the configured Mypy check, frontend TypeScript checking, ESLint, and the production build. Vite reports a bundle-size warning for the main and map chunks. Hosted browser verification is still pending; passing tests do not establish live-provider or deployed-browser behavior.

```powershell
.\.venv\Scripts\python.exe manage.py test planner
.\.venv\Scripts\python.exe -m ruff check backend
.\.venv\Scripts\python.exe -m mypy
npm run typecheck --prefix frontend
npm run lint --prefix frontend
npm run build --prefix frontend
```

On macOS/Linux, replace `.\.venv\Scripts\python.exe` with `.venv/bin/python`. Mypy currently checks the domain module. Tests cover threshold boundaries, strict load overrides, route timing, partial intervals, eligibility/ranking, forecast intervals and units, missing data, provider errors, and fewer alternatives. Mocked provider tests are distinct from live integration verification.

## Hosting and limits

`vercel.json` configures a Django deployment and frontend build. **A Vercel preview has not been verified, and no production deployment is claimed.** Configure secrets only as server environment variables, then verify the API, built assets, live route request, map, and mobile layout on the actual preview before release. A walkthrough outline is in [docs/LOOM_GUIDE.md](docs/LOOM_GUIDE.md).

Python runtime dependencies are declared in `requirements.txt`. Ruff and Mypy use `ruff.toml` and `mypy.ini`; keeping these settings separate avoids Vercel treating a tool-only `pyproject.toml` as the dependency manifest and skipping the runtime requirements.

The root `manage.py` delegates local commands to `backend/manage.py`. Vercel discovers the backend directory so it resolves `clearhaul.wsgi.application` to the correct file.

Request throttles, outbound budgets, and caches use process-local memory. They reset on restarts and do not coordinate across workers or serverless instances. **They are not an account-wide quota or spending ceiling.** Keep provider billing disabled where possible, configure provider-side restrictions/quotas, and inspect actual account usage before sharing a public deployment. Public endpoints are anonymous; this is a bounded prototype, not a hardened multi-user service.

Live routing depends on provider availability, account entitlement, and route feasibility. Three distinct alternatives are not guaranteed for every trip. The app does not fabricate a third route or silently switch providers. Basemap tile errors surface a notice while route data remains accessible. No truck navigation, closures, official warning coverage, vehicle-specific legality, or real-world safety outcome is guaranteed.

## Data attribution

- Routing and geocoding: [TomTom](https://developer.tomtom.com/).
- Hourly weather: [Open-Meteo](https://open-meteo.com/), subject to its [terms and free-use limits](https://open-meteo.com/en/terms). Forecast data attribution follows its published sources.
- Basemap: © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), using the public tile service under its [usage policy](https://operations.osmfoundation.org/policies/tiles/).

Check current provider terms and quotas before commercial use or wider distribution. Use official travel advisories and driver judgment alongside any output from this prototype.
