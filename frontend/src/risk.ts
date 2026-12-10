import type { Risk } from './types';

export const riskLabels = ['Low', 'Moderate', 'High', 'Severe', 'No travel'] as const;
export const riskColors = ['#3b876d', '#c59d33', '#d78037', '#c25151', '#7b2c43'] as const;
export const unknownColor = '#7b8790';
export function riskLabel(risk: Risk) { return risk === null ? 'Unknown' : riskLabels[risk]; }
export function riskColor(risk: Risk) { return risk === null ? unknownColor : riskColors[risk]; }
export const exposureKeys = ['low', 'moderate', 'high', 'severe', 'noTravel', 'unknown'] as const;
export function duration(seconds: number) {
  const minutes = Math.round(seconds / 60);
  return `${Math.floor(minutes / 60)}h ${minutes % 60}m`;
}
