import { Button, Chip } from '@mui/material';
import { ArrowLeft, ArrowRight, CloudRain, MapPin, Snowflake, Wind } from 'lucide-react';
import { DateTime } from 'luxon';
import type { Checkpoint, Route } from './types';
import { riskColor, riskLabel } from './risk';

type Props = { route: Route; checkpoint: Checkpoint | null; zone: string; onSelect: (id: string) => void };

export default function CheckpointPanel({ route, checkpoint, zone, onSelect }: Props) {
  if (!checkpoint) return null;
  const index = route.checkpoints.findIndex(point => point.id === checkpoint.id);
  const time = (value: string) => DateTime.fromISO(value).setZone(zone).toFormat('MMM d, h:mm a ZZZZ');
  const measured = (value: number | null, digits = 1) => value === null ? 'No data' : value.toFixed(digits);
  return <section className="checkpoint-panel" aria-labelledby="checkpoint-heading">
    <div className="checkpoint-title"><div><h2 id="checkpoint-heading"><MapPin size={17} />Checkpoint conditions</h2><p>Weather at the truck’s estimated arrival</p></div><div className="checkpoint-navigation"><Button aria-label="Previous checkpoint" size="small" disabled={index <= 0} onClick={() => onSelect(route.checkpoints[index - 1].id)}><ArrowLeft size={17} /></Button><span>{index + 1} / {route.checkpoints.length}</span><Button aria-label="Next checkpoint" size="small" disabled={index >= route.checkpoints.length - 1} onClick={() => onSelect(route.checkpoints[index + 1].id)}><ArrowRight size={17} /></Button></div></div>
    <div className="checkpoint-content">
      <div className="checkpoint-location"><Chip size="small" label={riskLabel(checkpoint.risk)} sx={{ color: riskColor(checkpoint.risk), background: `${riskColor(checkpoint.risk)}16`, fontSize: 12, fontWeight: 800, border: `1px solid ${riskColor(checkpoint.risk)}55` }} /><strong>Mile {checkpoint.distanceMiles.toFixed(1)}</strong><span>{checkpoint.latitude.toFixed(3)}°, {checkpoint.longitude.toFixed(3)}°</span><span>ETA {time(checkpoint.eta)}</span><span className="forecast-valid">Forecast {checkpoint.forecastAt ? time(checkpoint.forecastAt) : 'unavailable'}</span></div>
      <div className="checkpoint-weather"><div><Wind size={18} /><span>Wind</span><strong>{measured(checkpoint.windMph)}<small>{checkpoint.windMph !== null && ' mph'}</small></strong></div><div><CloudRain size={18} /><span>Rain</span><strong>{measured(checkpoint.rainInHour, 2)}<small>{checkpoint.rainInHour !== null && ' in/hr'}</small></strong></div><div><Snowflake size={18} /><span>Snow</span><strong>{measured(checkpoint.snowInHour, 2)}<small>{checkpoint.snowInHour !== null && ' in/hr'}</small></strong></div></div>
      <div className="checkpoint-reasons"><strong>What determines this risk</strong>{checkpoint.reasons.length ? <ul>{checkpoint.reasons.map(reason => <li key={reason}>{reason}</li>)}</ul> : <p>No conditions exceed the Low risk thresholds.</p>}</div>
    </div>
    <details className="checkpoint-list"><summary>All {route.checkpoints.length} checkpoints</summary><div className="checkpoint-table-wrap"><table><thead><tr><th>Checkpoint</th><th>ETA ({zone})</th><th>Risk</th><th>Wind</th><th>Rain</th><th>Snow</th></tr></thead><tbody>{route.checkpoints.map((point, pointIndex) => <tr key={point.id} className={point.id === checkpoint.id ? 'current' : ''}><td><button onClick={() => onSelect(point.id)} aria-label={`Select checkpoint ${pointIndex + 1} at mile ${point.distanceMiles.toFixed(1)}`}>Mile {point.distanceMiles.toFixed(1)}</button></td><td>{DateTime.fromISO(point.eta).setZone(zone).toFormat('MMM d, h:mm a')}</td><td><i style={{ background: riskColor(point.risk) }} />{riskLabel(point.risk)}</td><td>{measured(point.windMph)}{point.windMph !== null && ' mph'}</td><td>{measured(point.rainInHour, 2)}{point.rainInHour !== null && ' in/hr'}</td><td>{measured(point.snowInHour, 2)}{point.snowInHour !== null && ' in/hr'}</td></tr>)}</tbody></table></div></details>
  </section>;
}
