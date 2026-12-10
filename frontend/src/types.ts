export type Risk = 0 | 1 | 2 | 3 | 4 | null;
export type Place = { id: string; label: string; latitude: number; longitude: number };
export type Checkpoint = {
  id: string; latitude: number; longitude: number; distanceMiles: number; eta: string;
  forecastAt: string | null; windMph: number | null; rainInHour: number | null;
  snowInHour: number | null; risk: Risk; reasons: string[];
};
export type Route = {
  id: string; name: string; coordinates: [number, number][]; distanceMiles: number;
  durationSeconds: number; arrivalAt: string; checkpoints: Checkpoint[];
  segments: { coordinates: [number, number][]; risk: Risk; miles: number }[];
  exposureMiles: { low: number; moderate: number; high: number; severe: number; noTravel: number; unknown: number };
  averageRisk: number | null; eligible: boolean; status: 'eligible' | 'blocked' | 'unknown'; reason: string;
};
export type Plan = {
  mode: 'live' | 'example'; generatedAt: string; origin: Place; destination: Place;
  departureAt: string; loadLb: number; spacingMiles: number; recommendedRouteId: string | null;
  recommendationReason: string; warnings: string[]; providers: { routing: string; weather: string };
  routes: Route[];
  corridor: {
    baseAt: string; stepHours: number; frameCount: number; gridMiles: number;
    points: { latitude: number; longitude: number; risks: Risk[] }[]; warning: string | null;
  };
};
export type PlanInput = {
  origin: Place; destination: Place; departureAt: string; loadLb: number;
  spacingMiles: 10 | 25 | 50; mode: 'live' | 'example';
};
