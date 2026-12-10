# ClearHaul walkthrough guide

Aim for 5–10 minutes. Demonstrate the running application and explain one decision end to end. Distinguish live observations from mocked tests and synthetic example data throughout.

## Before recording

- Use a working local build or a preview you have actually checked. The current Vercel preview is not verified; do not present it as a completed production deployment.
- Run the test, lint, typecheck, and build commands from the README. Record actual results rather than relying on this outline.
- Check that the server has a TomTom key for a live demonstration. Do not open `.env`, provider dashboards, request URLs containing keys, or terminal history with credentials on screen.
- Choose a future departure within 48 hours and a lane that you have verified returns usable alternatives. If fewer than three are returned, explain the provider result honestly.
- Keep the labelled synthetic example available to demonstrate categories that are absent in current weather. Do not describe its route geometry or conditions as live.

## Suggested recording sequence

| Time | Show | Explain |
|---|---|---|
| 0:00–0:40 | Planner and map | ClearHaul compares arrival-time weather exposure across truck routes. It is a focused planning prototype. |
| 0:40–1:40 | Origin/destination selection, departure, timezone, load, interval | Selected places carry coordinates. The timezone is explicit. Cargo affects weather rules, not the provider's gross-vehicle weight. |
| 1:40–2:40 | Submit a verified live trip | Point out returned route count, distance, duration, arrival, exposure strips, and recommendation. If an error occurs, show preserved inputs and recovery. |
| 2:40–3:40 | Switch routes and click a checkpoint; open the checkpoint list | Follow one risk from the map to ETA, forecast-valid time, wind/rain/snow, and the rule explanation. Keyboard users can reach the same information in the list. |
| 3:40–4:30 | Corridor toggle and 0–48-hour slider | This is a common forecast hour across a sampled area. It does not recalculate route ETAs. Slider changes are local after the plan loads. Grey means Unknown. |
| 4:30–5:30 | Synthetic example, if useful | Say explicitly that the example is synthetic. Show load-sensitive or blocked/unknown states only if they actually appear for the chosen inputs. |
| 5:30–6:40 | Small code tour | Show the pure domain functions, provider normalization, orchestration, and one meaningful test. Avoid reading every file. |
| 6:40–7:30 | Check results and responsive view | State exact commands/results. Demonstrate mobile layout, route selection, and checkpoint access at the viewport you tested. |
| 7:30–8:00 | README limitations | Explain route availability, sampled forecasts, process-local budgets, and current deployment status. End with what is complete and what still needs verification. |

## Technical points to cover briefly

Recommendation is lexicographic: Severe miles, High miles, distance-weighted average risk, then duration. A faster route does not outweigh an earlier risk criterion. No travel and incomplete-weather routes are excluded; if all are excluded, no route is recommended.

Checkpoints include origin, destination, and the final partial interval. ETA interpolation follows provider progress, so unequal segment speeds affect forecast selection. Hourly wind is interpolated; preceding-hour precipitation uses the interval containing ETA. Missing values are not zero.

Risk thresholds use full precision and strict load comparisons. Choose one boundary test to explain, such as cargo exactly at a load threshold versus just above it. The current suite has 31 backend tests; rerun it and report the observed count before recording.

One MapLibre instance renders route/segment/checkpoint layers. Selecting a checkpoint on another route also selects that route. The map is lazy-loaded, the font is self-hosted, and forecast slider frames are already in memory.

## Claims to keep precise

- A green mocked test proves that tested contract, not a real provider's availability.
- The example is synthetic; it is not evidence that live routing or live weather works.
- A provider may return fewer alternatives. Never call duplicated geometry three distinct routes.
- The heatmap is a sampled visualization, not a measured continuous weather surface or accident probability.
- Local budgets are per process and reset on restart; they are not a global cost cap.
- Do not claim Vercel, production, cross-browser, accessibility, or mobile verification without showing the checks you actually completed.
- This tool does not replace road restrictions, closures, official alerts, or driver judgment.

After recording, check that the video opens without special permissions, audio is clear, no credentials are visible, and the demonstrated build matches the repository revision being shared. Add the real video and verified hosted URLs only once available.
