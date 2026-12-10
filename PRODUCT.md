# ClearHaul

<!-- impeccable:product-schema 1 -->

## Platform
web

## Stack
React, TypeScript, Material UI, Django, Django REST Framework, and MapLibre.

## Users
Truck drivers planning a trip before departure; assessment reviewers evaluating correctness and interface quality.

## Product Purpose
Compare weather exposure along alternative truck routes at each checkpoint's estimated arrival time. Explain the recommended route using the supplied risk and load rules.

## Capabilities and Constraints
Up to three provider routes when available; origin/destination, timezone-aware departure, cargo load; 10/25/50-mile checkpoints; ETA forecasts; risk classification and lexicographic ranking; routes/checkpoints/details on a map; corridor forecast and 0-48-hour slider. Unknown weather never means Low. No travel disqualifies recommendation. No accounts, persistent trip history, fleet dashboard, or AI chatbot. Behavior and limitations are documented in README.md; request and response shapes are in API_CONTRACT.md.

## Brand Commitments
ClearHaul uses dark teal and white, restrained operational controls, a map-led desktop layout, and a stacked mobile layout. Severity colors communicate weather risk; teal marks selections and actions.

## Data Sources
TomTom provides truck routes and geocoding; Open-Meteo provides hourly forecasts; OpenStreetMap provides the basemap. Live routing requires a server-side TomTom key. The labelled synthetic example remains distinct from live forecasts.

## Product Principles
- Explain the decision with actual exposure and arrival-time facts.
- Keep the required workflow complete and easy to inspect.
- Treat incomplete forecasts and blocked routes explicitly.
- Keep infrastructure small and provider usage bounded; process-local budgets do not guarantee account-wide free usage.

## Publication and Deployment
The source repository is [Arnavshukla09/ClearHaul](https://github.com/Arnavshukla09/ClearHaul). Vercel setup and deployment are handled by the repository owner. Hosted behavior and live provider access still require verification.
