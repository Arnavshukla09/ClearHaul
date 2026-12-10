import { Check, Clock3, ShieldCheck, TriangleAlert } from 'lucide-react';
import { DateTime } from 'luxon';
import type { Plan, Route } from './types';
import { duration, exposureKeys, riskColors, unknownColor } from './risk';

type Props = { plan: Plan; selectedId: string | null; zone: string; onSelect: (id: string) => void };

function Exposure({ route }: { route: Route }) {
  const colors = [...riskColors, unknownColor];
  const summary = exposureKeys.map((key, index) => `${['Low', 'Moderate', 'High', 'Severe', 'No travel', 'Unknown'][index]}: ${route.exposureMiles[key].toFixed(1)} miles`).join(', ');
  return <div className="exposure-track" role="img" aria-label={`Weather exposure: ${summary}`} title={summary}>
    {exposureKeys.map((key, index) => route.exposureMiles[key] > 0 && <span key={key} style={{ flexGrow: route.exposureMiles[key], background: colors[index] }} />)}
  </div>;
}

export default function RouteComparison({ plan, selectedId, zone, onSelect }: Props) {
  return <section className="route-comparison" aria-labelledby="route-heading">
    <div className="section-title"><h2 id="route-heading">Your route options</h2><span>{plan.routes.length} found</span></div>
    <div className="route-options" role="group" aria-label="Select a route">
      {plan.routes.map((route, index) => {
        const selected = route.id === selectedId;
        const recommended = route.id === plan.recommendedRouteId;
        return <button key={route.id} type="button" className={`route-option${selected ? ' selected' : ''}`} aria-pressed={selected} onClick={() => onSelect(route.id)}>
          <div className="route-option-top"><span className={`route-number${selected ? ' active' : ''}`}>{selected ? <Check size={13} strokeWidth={3} /> : index + 1}</span><strong>{route.name || `Route ${index + 1}`}</strong>{recommended && <span className="recommended-tag"><ShieldCheck size={12} />Recommended</span>}{route.status === 'blocked' && <span className="blocked-tag">No travel</span>}{route.status === 'unknown' && <span className="unknown-tag">Incomplete</span>}</div>
          <div className="route-key-values"><span><Clock3 size={13} />{duration(route.durationSeconds)}</span><span>{Math.round(route.distanceMiles).toLocaleString()} mi</span><span>Arrive {DateTime.fromISO(route.arrivalAt).setZone(zone).toFormat('h:mm a')}</span></div>
          <Exposure route={route} />
          <div className="route-exposure-values"><span><i style={{ background: riskColors[3] }} />Severe <b>{route.exposureMiles.severe.toFixed(1)} mi</b></span><span><i style={{ background: riskColors[2] }} />High <b>{route.exposureMiles.high.toFixed(1)} mi</b></span></div>
          {route.status !== 'eligible' && <p className="route-status-reason"><TriangleAlert size={13} />{route.reason}</p>}
        </button>;
      })}
    </div>
    <div className={`recommendation${plan.recommendedRouteId ? '' : ' unavailable'}`}>
      {plan.recommendedRouteId ? <ShieldCheck size={19} /> : <TriangleAlert size={19} />}
      <div><strong>{plan.recommendedRouteId ? 'Why this route' : 'No eligible recommendation'}</strong><p>{plan.recommendationReason}</p></div>
    </div>
    <p className="comparison-note">Priority: fewer Severe miles, then High miles, average risk, and travel time. No travel or missing forecasts exclude a recommendation.</p>
  </section>;
}
