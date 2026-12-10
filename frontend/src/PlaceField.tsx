import { useEffect, useState } from 'react';
import { Autocomplete, CircularProgress, TextField } from '@mui/material';
import { requestJson } from './api';
import type { Place } from './types';

type Props = { label: string; value: Place | null; onChange: (place: Place | null) => void; disabled?: boolean };

export default function PlaceField({ label, value, onChange, disabled }: Props) {
  const [query, setQuery] = useState(value?.label ?? '');
  const [options, setOptions] = useState<Place[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (query.trim().length < 3 || value || disabled) return;
    const controller = new AbortController();
    const timer = window.setTimeout(async () => {
      setLoading(true);
      setError('');
      try {
        const data = await requestJson<{ places: Place[] }>(`/api/places?q=${encodeURIComponent(query.trim())}`, { signal: controller.signal });
        setOptions(data.places);
      } catch (cause) {
        if (!controller.signal.aborted) setError(cause instanceof Error ? cause.message : 'Could not find places. Try again.');
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    }, 400);
    return () => { window.clearTimeout(timer); controller.abort(); };
  }, [query, value, disabled]);

  return <Autocomplete<Place>
    fullWidth
    disabled={disabled}
    options={value && !options.some(option => option.id === value.id) ? [value, ...options] : options}
    value={value}
    inputValue={value?.label ?? query}
    getOptionLabel={option => option.label}
    isOptionEqualToValue={(option, selected) => option.id === selected.id}
    filterOptions={items => items}
    onChange={(_, selected) => { onChange(selected); setQuery(selected?.label ?? ''); setError(''); setLoading(false); }}
    onInputChange={(_, text, reason) => {
      if (reason === 'input' || reason === 'clear') {
        setQuery(text);
        onChange(null);
        setOptions([]);
        setError('');
        setLoading(false);
      }
    }}
    loading={loading}
    noOptionsText={query.length < 3 ? 'Type at least 3 characters' : 'No matching places'}
    renderInput={params => <TextField {...params} label={label} error={Boolean(error)} helperText={error || undefined}
      slotProps={{ input: { ...params.InputProps, endAdornment: <>{loading && <CircularProgress size={16} color="inherit" />}{params.InputProps.endAdornment}</> } }} />}
  />;
}
