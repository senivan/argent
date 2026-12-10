import { createHmac, timingSafeEqual } from 'node:crypto';
import { env } from '$env/dynamic/private';
import { CatalogueApiError } from './catalogue';

export function mediaSession(timestamp: string) {
  return createHmac('sha256', env.ARGENT_MEDIA_TOKEN ?? '')
    .update(timestamp)
    .digest('hex');
}
export function mediaAuthenticated(cookie: string | undefined) {
  if (!env.ARGENT_MEDIA_TOKEN || !cookie) return false;
  const [timestamp, signature] = cookie.split('.');
  const expected = mediaSession(timestamp ?? '');
  return (
    !!signature &&
    /^[a-f0-9]{64}$/.test(signature) &&
    Number(timestamp) > Date.now() - 8 * 60 * 60 * 1000 &&
    Number(timestamp) <= Date.now() &&
    timingSafeEqual(Buffer.from(signature), Buffer.from(expected))
  );
}
export async function mediaFetch(
  fetcher: typeof fetch,
  path: string,
  init?: RequestInit,
) {
  const response = await fetcher(
    new URL(
      '/photography' + path,
      env.ARGENT_API_BASE_URL ?? 'http://127.0.0.1:8000',
    ),
    {
      ...init,
      headers: {
        ...init?.headers,
        authorization: 'Bearer ' + (env.ARGENT_MEDIA_TOKEN ?? ''),
      },
      signal: AbortSignal.timeout(180000),
    },
  );
  if (!response.ok) {
    const body = await response
      .json()
      .catch(() => ({ detail: 'Private media service unavailable.' }));
    const detail =
      typeof body.detail === 'string'
        ? body.detail
        : JSON.stringify(body.detail);
    throw new CatalogueApiError(response.status, detail);
  }
  return response;
}
export async function mediaApi<T>(
  fetcher: typeof fetch,
  path: string,
  init?: RequestInit,
): Promise<T> {
  return (await mediaFetch(fetcher, path, init)).json();
}
