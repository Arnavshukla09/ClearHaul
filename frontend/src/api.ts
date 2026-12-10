export async function requestJson<T>(url: string, options?: RequestInit): Promise<T> {
  const response = await fetch(url, options);
  const body = await response.json().catch(() => null);
  if (!response.ok) {
    throw new Error(body?.error?.message ?? `The server returned ${response.status}. Please try again.`);
  }
  if (!body) throw new Error('The server returned an unreadable response. Please try again.');
  return body as T;
}
