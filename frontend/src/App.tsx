import { lazy, Suspense, useEffect, useState } from 'react';
import { Alert, Button, Chip, CircularProgress, FormControl, FormControlLabel, InputAdornment, InputLabel, MenuItem, Select, Slider, Switch, TextField, ToggleButton, ToggleButtonGroup } from '@mui/material';
import { ArrowRight, ArrowUpDown, Clock3, CloudSun, Info, Map, Route as RouteIcon, ShieldCheck, Truck, X } from 'lucide-react';
import { DateTime } from 'luxon';
import { requestJson } from './api';
import type { Plan, PlanInput, Place } from './types';
import { riskColors, riskLabels, unknownColor } from './risk';
import PlaceField from './PlaceField';
import RouteComparison from './RouteComparison';
import CheckpointPanel from './CheckpointPanel';

const chicago: Place = { id: 'chicago', label: 'Chicago, IL, United States', latitude: 41.8781, longitude: -87.6298 };
const detroit: Place = { id: 'detroit', label: 'Detroit, MI, United States', latitude: 42.3314, longitude: -83.0458 };
const zones = ['America/New_York', 'America/Chicago', 'America/Denver', 'America/Los_Angeles', 'America/Phoenix', 'UTC'];
const initialDeparture = () => DateTime.now().setZone('America/Chicago').plus({ hours: 1 }).startOf('hour').toFormat("yyyy-MM-dd'T'HH:mm");
const TripMap = lazy(() => import('./TripMap'));

export default function App() {
  const [origin, setOrigin] = useState<Place | null>(chicago);
  const [destination, setDestination] = useState<Place | null>(detroit);
  const [departure, setDeparture] = useState(initialDeparture);
  const [zone, setZone] = useState('America/Chicago');
  const [load, setLoad] = useState('28000');
  const [spacing, setSpacing] = useState<10 | 25 | 50>(25);
  const [health, setHealth] = useState<{ status: string; routingConfigured: boolean } | null>(null);
  const [healthError, setHealthError] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [plan, setPlan] = useState<Plan | null>(null);
  const [selectedRouteId, setSelectedRouteId] = useState<string | null>(null);
  const [selectedCheckpointId, setSelectedCheckpointId] = useState<string | null>(null);
  const [planZone, setPlanZone] = useState('America/Chicago');
  const [frame, setFrame] = useState(0);
  const [showCorridor, setShowCorridor] = useState(true);
  const [showMethod, setShowMethod] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    requestJson<{ status: string; routingConfigured: boolean }>('/api/health', { signal: controller.signal })
      .then(setHealth).catch(() => { if (!controller.signal.aborted) setHealthError(true); });
    return () => controller.abort();
  }, []);

  async function runPlan(mode: 'live' | 'example') {
    setError('');
    const selectedOrigin = mode === 'example' ? chicago : origin;
    const selectedDestination = mode === 'example' ? detroit : destination;
    const parsedDeparture = DateTime.fromISO(departure, { zone });
    const hoursFromNow = parsedDeparture.diffNow('hours').hours;
    if (!selectedOrigin || !selectedDestination) { setError('Choose an origin and destination from the place suggestions.'); return; }
    if (!parsedDeparture.isValid || parsedDeparture.toFormat("yyyy-MM-dd'T'HH:mm") !== departure) { setError('Enter a valid departure time in the selected timezone.'); return; }
    if (parsedDeparture.getPossibleOffsets().length > 1) { setError('That local time occurs twice when daylight saving time ends. Choose a departure outside the repeated hour.'); return; }
    if (hoursFromNow < 0 || hoursFromNow > 48) { setError('Choose a departure within the next 48 hours.'); return; }
    if (load.trim() === '' || !Number.isFinite(Number(load)) || Number(load) < 0 || Number(load) > 100000) { setError('Load weight must be between 0 and 100,000 lb.'); return; }
    if (selectedOrigin.latitude === selectedDestination.latitude && selectedOrigin.longitude === selectedDestination.longitude) { setError('Origin and destination must be different places.'); return; }
    if (mode === 'live' && health && !health.routingConfigured) { setError('Live routing is not configured on this server. Explore the labelled synthetic example, or configure the server routing key.'); return; }
    const input: PlanInput = { origin: selectedOrigin, destination: selectedDestination, departureAt: parsedDeparture.toISO()!, loadLb: Number(load), spacingMiles: spacing, mode };
    setLoading(true);
    try {
      const result = await requestJson<Plan>('/api/plan', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(input) });
      setPlan(result);
      const route = result.routes.find(item => item.id === result.recommendedRouteId) ?? result.routes[0];
      setSelectedRouteId(route?.id ?? null);
      setSelectedCheckpointId(route?.checkpoints[0]?.id ?? null);
      setPlanZone(zone);
      setFrame(0);
      if (mode === 'example') { setOrigin(chicago); setDestination(detroit); }
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'The trip could not be planned. Please try again.');
    } finally { setLoading(false); }
  }

  function selectRoute(id: string) {
    setSelectedRouteId(id);
    setSelectedCheckpointId(plan?.routes.find(route => route.id === id)?.checkpoints[0]?.id ?? null);
  }

  function selectCheckpoint(id: string, routeId?: string) {
    if (routeId) setSelectedRouteId(routeId);
    setSelectedCheckpointId(id);
  }

  const selectedRoute = plan?.routes.find(route => route.id === selectedRouteId);
  const selectedCheckpoint = selectedRoute?.checkpoints.find(point => point.id === selectedCheckpointId) ?? null;
  const forecastTime = plan ? DateTime.fromISO(plan.corridor.baseAt).plus({ hours: frame }).setZone(planZone) : null;
  const lastFrame = plan ? Math.max(0, plan.corridor.frameCount - 1) : 48;

  return <div className="app">
    <header className="app-header"><a className="brand" href="/" aria-label="ClearHaul trip planner home"><span className="brand-mark"><Truck size={22} strokeWidth={1.8} /></span><span>Clear<span className="brand-light">Haul</span></span></a><div className="header-divider" /><span className="header-subtitle">Weather-aware trip planning</span><div className="header-right"><span className="header-location">Built for the road ahead</span><button className="method-button" onClick={() => setShowMethod(value => !value)} aria-expanded={showMethod}><Info size={16} />How risk works</button></div></header>
    {showMethod && <section className="method-panel"><button aria-label="Close risk explanation" onClick={() => setShowMethod(false)}><X size={18} /></button><h2>A recommendation you can inspect</h2><p>Wind, rain, and snow are assessed at each checkpoint’s arrival time. The highest category wins. Load rules can raise wind risk. A route with No travel conditions or an incomplete forecast is excluded from recommendation.</p><p>Eligible routes are ranked by Severe exposure, then High exposure, distance-weighted average risk, and travel time. Corridor colors are an approximate forecast field at the slider’s time, independent of route arrival times.</p><p>This is an assessment prototype, not a substitute for road closures, official warnings, vehicle restrictions, or a driver’s judgment.</p></section>}
    <main className="planner-layout">
      <aside className="trip-panel">
        <div className="planner-heading"><div><h1>Trip planner</h1><p>A better view of the miles ahead.</p></div><div className="heading-symbol"><RouteIcon size={22} strokeWidth={1.6} /></div></div>
        <form className="trip-form" noValidate onSubmit={event => { event.preventDefault(); void runPlan('live'); }}>
          <div className="place-fields"><span className="place-rail" aria-hidden="true"><i /><span /><i /></span><div><PlaceField label="Origin" value={origin} onChange={setOrigin} disabled={loading} /><PlaceField label="Destination" value={destination} onChange={setDestination} disabled={loading} /></div><button className="swap-button" type="button" disabled={loading} aria-label="Swap origin and destination" onClick={() => { setOrigin(destination); setDestination(origin); }}><ArrowUpDown size={15} /></button></div>
          <TextField fullWidth label="Departure date & time" type="datetime-local" value={departure} onChange={event => setDeparture(event.target.value)} disabled={loading} slotProps={{ inputLabel: { shrink: true } }} />
          <FormControl fullWidth size="small"><InputLabel id="timezone-label">Departure timezone</InputLabel><Select labelId="timezone-label" label="Departure timezone" value={zone} onChange={event => setZone(event.target.value)} disabled={loading}>{zones.map(item => <MenuItem key={item} value={item}>{item.replace('America/', '').replaceAll('_', ' ')}{item.startsWith('America/') && ' (US)'}</MenuItem>)}</Select></FormControl>
          <div className="form-note"><Clock3 size={12} aria-hidden="true" />Depart within the next 48 hours.</div>
          <TextField fullWidth label="Cargo load weight" type="number" value={load} onChange={event => setLoad(event.target.value)} disabled={loading} slotProps={{ htmlInput: { min: 0, max: 100000, step: 100 }, input: { endAdornment: <InputAdornment position="end">lb</InputAdornment> } }} />
          <fieldset className="interval-field"><legend>Weather checkpoints</legend><ToggleButtonGroup exclusive fullWidth size="small" value={spacing} aria-label="Weather checkpoint interval" onChange={(_, value: 10 | 25 | 50 | null) => { if (value) setSpacing(value); }} disabled={loading}>{([10, 25, 50] as const).map(value => <ToggleButton key={value} value={value} aria-label={`Every ${value} miles`}>{value} mi</ToggleButton>)}</ToggleButtonGroup><span>Distance between forecast checks along each route.</span></fieldset>
          {error && <Alert severity="error" className="form-alert" role="alert">{error}</Alert>}
          <Button type="submit" variant="contained" fullWidth size="large" disabled={loading || (health !== null && !health.routingConfigured)} endIcon={loading ? <CircularProgress size={17} color="inherit" /> : <ArrowRight size={18} />}>{loading ? 'Analyzing your trip…' : 'Plan trip'}</Button>
          <div className="service-status" role="status"><span className={`service-dot${health?.routingConfigured ? ' online' : ''}`} />{health?.routingConfigured ? 'Live routing & hourly forecasts' : healthError ? 'API is unavailable. Check the server and retry.' : health ? 'Live routing needs a server key' : 'Checking routing availability…'}</div>
        </form>
        <div className="example-callout"><CloudSun size={20} /><div><p>{plan?.mode === 'example' ? 'You’re viewing synthetic conditions.' : 'Take a look before you plan.'}</p><button type="button" disabled={loading} onClick={() => void runPlan('example')}>Explore Chicago → Detroit example<ArrowRight size={13} /></button><span>Illustrative routes and weather. No live data.</span></div></div>
        {loading && <div className="analysis-state" role="status"><CircularProgress size={18} /><div><strong>Comparing routes and conditions</strong><p>Sampling each route, matching forecasts to arrival times, and ranking exposure.</p></div></div>}
        {plan ? <RouteComparison plan={plan} selectedId={selectedRouteId} zone={planZone} onSelect={selectRoute} /> : <div className="empty-comparison"><ShieldCheck size={23} strokeWidth={1.5} /><h2>More than the fastest route.</h2><p>Compare weather exposure across alternatives and see what’s driving the recommendation.</p><div><span>Route alternatives</span><span>Arrival-time forecasts</span><span>Load-aware risk</span></div></div>}
        <footer className="sidebar-footer">A focused planning prototype.<br />Always check official travel advisories.</footer>
      </aside>
      <section className="map-workspace" aria-label="Trip map and weather detail">
        <div className="map-region"><Suspense fallback={<div className="map-shell map-loading" role="status"><CircularProgress size={22} /><span>Loading map…</span></div>}><TripMap plan={plan} selectedRouteId={selectedRouteId} selectedCheckpointId={selectedCheckpointId} frame={frame} showCorridor={showCorridor} onRoute={selectRoute} onCheckpoint={selectCheckpoint} /></Suspense>{plan?.mode === 'example' && <div className="example-map-banner"><CloudSun size={15} /><strong>Synthetic example</strong><span>Illustrative conditions · not a live forecast</span></div>}{plan && <div className="map-trip-label"><span>{plan.origin.label.split(',')[0]}</span><ArrowRight size={15} /><span>{plan.destination.label.split(',')[0]}</span><Chip size="small" label={`${plan.spacingMiles}-mile checks`} /></div>}</div>
        <section className={`forecast-panel${!plan ? ' inactive' : ''}`} aria-labelledby="forecast-heading"><div className="forecast-heading"><div><h2 id="forecast-heading"><CloudSun size={18} />Corridor forecast</h2><p>Explore one hour across the whole trip area.</p></div><FormControlLabel control={<Switch size="small" checked={showCorridor} onChange={(_, checked) => setShowCorridor(checked)} disabled={!plan} />} label="Show layer" /></div><div className="forecast-timeline"><div className="forecast-current"><strong>{forecastTime ? forecastTime.toFormat('EEE, MMM d · h:mm a') : 'Plan a trip to explore'}</strong><span>{forecastTime ? `${forecastTime.toFormat('ZZZZ')} · +${frame}h from ${DateTime.fromISO(plan!.corridor.baseAt).setZone(planZone).toFormat('MMM d, h a')}` : 'Hourly forecast · 0–48 hours'}</span></div><div className="slider-wrap"><Slider value={frame} min={0} max={lastFrame} step={1} onChange={(_, value) => setFrame(value as number)} disabled={!plan} aria-label="Corridor forecast hour" getAriaValueText={value => `${value} hours ahead, ${plan ? DateTime.fromISO(plan.corridor.baseAt).plus({ hours: value }).setZone(planZone).toFormat('MMM d, h:mm a ZZZZ') : ''}`} marks={[{ value: 0, label: '+0h' }, { value: 12, label: '+12' }, { value: 24, label: '+24' }, { value: 36, label: '+36' }, { value: lastFrame, label: '+48h' }]} /><div className="forecast-hint">Changing this hour updates the corridor layer; route risk stays tied to arrival times.</div></div></div><div className="risk-legend" aria-label="Risk legend">{riskLabels.map((label, index) => <span key={label}><i style={{ background: riskColors[index] }} />{label}</span>)}<span><i style={{ background: unknownColor }} />Unknown</span>{plan && <span className="grid-resolution">~{plan.corridor.gridMiles.toFixed(0)} mi grid</span>}</div>{plan?.corridor.warning && <p className="corridor-warning"><Info size={13} />{plan.corridor.warning}</p>}</section>
        {plan && plan.warnings.length > 0 && <div className="plan-warnings" role="status">{plan.warnings.map(warning => <Alert severity="warning" key={warning}>{warning}</Alert>)}</div>}
        {selectedRoute ? <CheckpointPanel route={selectedRoute} checkpoint={selectedCheckpoint} zone={planZone} onSelect={setSelectedCheckpointId} /> : <div className="checkpoint-empty"><Map size={20} /><p>Select a route to inspect weather at each checkpoint.</p><span>Details stay accessible here, alongside the map.</span></div>}
        <footer className="data-footer">{plan ? <><span>{plan.mode === 'example' ? 'Synthetic example data' : <><span>Routing: {plan.providers.routing} · Weather: </span><a href="https://open-meteo.com/" target="_blank" rel="noreferrer">Open-Meteo</a></>}</span><span>Generated {DateTime.fromISO(plan.generatedAt).setZone(planZone).toFormat('MMM d, h:mm a ZZZZ')}</span></> : <><span>Routing: TomTom · Weather: <a href="https://open-meteo.com/" target="_blank" rel="noreferrer">Open-Meteo</a></span><span>Map © OpenStreetMap contributors</span></>}</footer>
      </section>
    </main>
  </div>;
}
