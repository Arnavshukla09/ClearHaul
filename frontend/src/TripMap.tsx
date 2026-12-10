import { useEffect, useRef, useState } from 'react';
import maplibregl, { type GeoJSONSource, type Map as MapInstance, type ExpressionSpecification } from 'maplibre-gl';
import { Button } from '@mui/material';
import { Crosshair, Layers, MapPin, TriangleAlert } from 'lucide-react';
import type { Checkpoint, Plan, Risk } from './types';
import { riskColors, unknownColor } from './risk';

type Props = {
  plan: Plan | null; selectedRouteId: string | null; selectedCheckpointId: string | null;
  frame: number; showCorridor: boolean; onRoute: (id: string) => void; onCheckpoint: (id: string, routeId?: string) => void;
};
const emptyCollection = (): GeoJSON.FeatureCollection => ({ type: 'FeatureCollection', features: [] });
const colorExpression: ExpressionSpecification = ['match', ['get', 'risk'], 0, riskColors[0], 1, riskColors[1], 2, riskColors[2], 3, riskColors[3], 4, riskColors[4], unknownColor];
const riskValue = (risk: Risk) => risk === null ? -1 : risk;

function fitPlan(map: MapInstance, plan: Plan) {
  const bounds = new maplibregl.LngLatBounds();
  plan.routes.forEach(route => route.coordinates.forEach(point => bounds.extend(point)));
  if (!bounds.isEmpty()) map.fitBounds(bounds, { padding: { top: 75, right: 65, bottom: 75, left: 65 }, maxZoom: 10, duration: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 0 : 800 });
}

export default function TripMap({ plan, selectedRouteId, selectedCheckpointId, frame, showCorridor, onRoute, onCheckpoint }: Props) {
  const container = useRef<HTMLDivElement>(null);
  const map = useRef<MapInstance | null>(null);
  const callbacks = useRef({ onRoute, onCheckpoint });
  const [ready, setReady] = useState(false);
  const [mapError, setMapError] = useState(false);
  const [basemapError, setBasemapError] = useState(false);
  const [expandedLegend, setExpandedLegend] = useState(false);

  useEffect(() => { callbacks.current = { onRoute, onCheckpoint }; }, [onRoute, onCheckpoint]);

  useEffect(() => {
    if (!container.current) return;
    let instance: MapInstance;
    try {
      instance = new maplibregl.Map({
        container: container.current,
        style: {
          version: 8,
          sources: { osm: { type: 'raster', tiles: ['https://tile.openstreetmap.org/{z}/{x}/{y}.png'], tileSize: 256, attribution: '© <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">OpenStreetMap contributors</a>', maxzoom: 19 } },
          layers: [{ id: 'ground', type: 'background', paint: { 'background-color': '#e8efeb' } }, { id: 'basemap', type: 'raster', source: 'osm', paint: { 'raster-saturation': -0.7, 'raster-opacity': 0.9 } }],
        },
        center: [-86.3, 42.25], zoom: 5.6, minZoom: 2, maxZoom: 17,
        attributionControl: { compact: true },
      });
    } catch {
      window.requestAnimationFrame(() => setMapError(true));
      return;
    }
    map.current = instance;
    instance.addControl(new maplibregl.NavigationControl({ visualizePitch: false, showCompass: false }), 'top-right');
    instance.on('load', () => {
      ['routes', 'segments', 'checkpoints', 'corridor', 'unknown', 'endpoints'].forEach(id => instance.addSource(id, { type: 'geojson', data: emptyCollection() }));
      instance.addLayer({ id: 'forecast-heatmap', type: 'heatmap', source: 'corridor', paint: {
        'heatmap-weight': ['interpolate', ['linear'], ['get', 'risk'], 0, 0.14, 4, 1],
        'heatmap-intensity': 0.8,
        'heatmap-radius': ['interpolate', ['linear'], ['zoom'], 3, 18, 7, 45, 10, 65],
        'heatmap-opacity': 0.5,
        'heatmap-color': ['interpolate', ['linear'], ['heatmap-density'], 0, 'rgba(59,135,109,0)', 0.1, '#87b697', 0.28, '#d1bc65', 0.5, '#e39b60', 0.72, '#cf6873', 1, '#792b51'],
      } });
      instance.addLayer({ id: 'unknown-coverage', type: 'circle', source: 'unknown', paint: { 'circle-radius': 9, 'circle-color': '#a5adb4', 'circle-opacity': 0.18, 'circle-stroke-color': '#66757f', 'circle-stroke-width': 1.2, 'circle-stroke-opacity': 0.65 } });
      instance.addLayer({ id: 'route-halo', type: 'line', source: 'routes', layout: { 'line-join': 'round', 'line-cap': 'round' }, paint: { 'line-color': '#ffffff', 'line-width': ['case', ['get', 'selected'], 10, 7], 'line-opacity': 0.9 } });
      instance.addLayer({ id: 'route-lines', type: 'line', source: 'routes', layout: { 'line-join': 'round', 'line-cap': 'round' }, paint: { 'line-color': ['case', ['get', 'selected'], '#0c6366', '#78939a'], 'line-width': ['case', ['get', 'selected'], 6, 4], 'line-opacity': ['case', ['get', 'selected'], 1, 0.7] } });
      instance.addLayer({ id: 'risk-segments', type: 'line', source: 'segments', layout: { 'line-join': 'round', 'line-cap': 'round' }, paint: { 'line-color': colorExpression, 'line-width': ['case', ['get', 'activeRoute'], 5.5, 3.5], 'line-opacity': ['case', ['get', 'activeRoute'], 0.95, 0.55] } });
      instance.addLayer({ id: 'checkpoint-points', type: 'circle', source: 'checkpoints', paint: { 'circle-radius': ['case', ['get', 'selected'], 8.5, ['get', 'activeRoute'], 5, 3.5], 'circle-color': colorExpression, 'circle-opacity': ['case', ['get', 'activeRoute'], 1, 0.7], 'circle-stroke-width': ['case', ['get', 'selected'], 3, 1.5], 'circle-stroke-color': '#ffffff' } });
      instance.addLayer({ id: 'trip-endpoints', type: 'circle', source: 'endpoints', paint: { 'circle-radius': 7, 'circle-color': '#0b5053', 'circle-stroke-width': 3, 'circle-stroke-color': '#ffffff' } });
      instance.on('click', 'route-lines', event => {
        if (instance.queryRenderedFeatures(event.point, { layers: ['checkpoint-points'] }).length) return;
        const id = event.features?.[0]?.properties?.routeId;
        if (typeof id === 'string') callbacks.current.onRoute(id);
      });
      instance.on('click', 'checkpoint-points', event => {
        const properties = event.features?.[0]?.properties;
        if (typeof properties?.checkpointId === 'string') callbacks.current.onCheckpoint(properties.checkpointId, properties.routeId);
      });
      for (const layer of ['route-lines', 'checkpoint-points']) {
        instance.on('mouseenter', layer, () => { instance.getCanvas().style.cursor = 'pointer'; });
        instance.on('mouseleave', layer, () => { instance.getCanvas().style.cursor = ''; });
      }
      setReady(true);
    });
    instance.on('error', event => {
      if (('sourceId' in event && event.sourceId === 'osm') || /tile|openstreetmap/i.test(event.error.message)) setBasemapError(true);
      else setMapError(true);
    });
    const observer = new ResizeObserver(() => instance.resize());
    observer.observe(container.current);
    return () => { observer.disconnect(); instance.remove(); map.current = null; };
  }, []);

  useEffect(() => {
    if (!ready || !map.current || !plan) return;
    fitPlan(map.current, plan);
  }, [plan, ready]);

  useEffect(() => {
    const instance = map.current;
    if (!ready || !instance) return;
    const update = (id: string, features: GeoJSON.Feature[]) => (instance.getSource(id) as GeoJSONSource).setData({ type: 'FeatureCollection', features });
    update('routes', plan?.routes.map(route => ({ type: 'Feature', properties: { routeId: route.id, selected: route.id === selectedRouteId }, geometry: { type: 'LineString', coordinates: route.coordinates } })) ?? []);
    const orderedRoutes = [...(plan?.routes ?? [])].sort((a, b) => Number(a.id === selectedRouteId) - Number(b.id === selectedRouteId));
    update('segments', orderedRoutes.flatMap(route => route.segments.map(segment => ({ type: 'Feature', properties: { risk: riskValue(segment.risk), activeRoute: route.id === selectedRouteId }, geometry: { type: 'LineString', coordinates: segment.coordinates } }))));
    update('checkpoints', orderedRoutes.flatMap(route => route.checkpoints.map((checkpoint: Checkpoint) => ({ type: 'Feature', properties: { risk: riskValue(checkpoint.risk), routeId: route.id, checkpointId: checkpoint.id, activeRoute: route.id === selectedRouteId, selected: route.id === selectedRouteId && checkpoint.id === selectedCheckpointId }, geometry: { type: 'Point', coordinates: [checkpoint.longitude, checkpoint.latitude] } }))));
    update('endpoints', plan ? [plan.origin, plan.destination].map(place => ({ type: 'Feature', properties: {}, geometry: { type: 'Point', coordinates: [place.longitude, place.latitude] } })) : []);
  }, [plan, selectedRouteId, selectedCheckpointId, ready]);

  useEffect(() => {
    const instance = map.current;
    if (!ready || !instance) return;
    const known: GeoJSON.Feature[] = [];
    const unknown: GeoJSON.Feature[] = [];
    if (showCorridor) plan?.corridor.points.forEach(point => {
      const risk = point.risks[frame] ?? null;
      const feature: GeoJSON.Feature = { type: 'Feature', properties: { risk: riskValue(risk) }, geometry: { type: 'Point', coordinates: [point.longitude, point.latitude] } };
      (risk === null ? unknown : known).push(feature);
    });
    (instance.getSource('corridor') as GeoJSONSource).setData({ type: 'FeatureCollection', features: known });
    (instance.getSource('unknown') as GeoJSONSource).setData({ type: 'FeatureCollection', features: unknown });
  }, [plan, frame, showCorridor, ready]);

  return <div className="map-shell">
    <div ref={container} className="map-canvas" role="region" aria-label="Interactive trip map. Route and checkpoint information is also available in the adjacent list." />
    <div className="map-top-label"><span className="map-label-dot" />{plan ? 'Route comparison' : 'Great Lakes · United States'}<span className="map-label-secondary">{plan ? `${plan.routes.length} alternatives` : 'Ready to explore'}</span></div>
    {plan && <Button className="fit-button" size="small" variant="contained" startIcon={<Crosshair size={16} />} onClick={() => map.current && fitPlan(map.current, plan)}>Fit routes</Button>}
    {!plan && <div className="map-intro"><MapPin size={24} strokeWidth={1.6} /><div><strong>Weather belongs in your route decision.</strong><p>Plan a trip to see alternatives, checkpoint conditions, and the forecast ahead.</p></div></div>}
    {mapError && <div className="map-notice" role="status"><TriangleAlert size={17} />Map rendering is unavailable. Use route and checkpoint details below.</div>}
    {!mapError && basemapError && <div className="map-notice" role="status"><TriangleAlert size={17} />Some basemap tiles could not load. Routes and forecast layers remain available.</div>}
    <button className="map-layer-button" onClick={() => setExpandedLegend(value => !value)} aria-expanded={expandedLegend}><Layers size={17} />Map layers</button>
    {expandedLegend && <div className="map-layer-note"><strong>Reading this map</strong><p>Colored route segments show conditions at the truck’s ETA. The soft corridor overlay shows one selected forecast hour.</p><p>Grey circles mean no forecast coverage. Route details remain the categorical source of truth.</p></div>}
  </div>;
}
