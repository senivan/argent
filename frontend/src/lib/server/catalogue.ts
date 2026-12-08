import { env } from '$env/dynamic/private';
import { error } from '@sveltejs/kit';
import type {
  CatalogueRecord,
  Page,
  Reference,
  References,
} from '$lib/catalogue';
import { resources } from '$lib/catalogue';

export class CatalogueApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message);
  }
}

function messageFrom(body: unknown): string {
  if (typeof body !== 'object' || body === null || !('detail' in body))
    return 'Catalogue request failed.';
  if (typeof body.detail === 'string') return body.detail;
  if (Array.isArray(body.detail)) {
    return body.detail
      .map((issue) => {
        const field = Array.isArray(issue.loc)
          ? issue.loc.slice(1).join('.')
          : '';
        return field ? `${field} — ${issue.msg}` : issue.msg;
      })
      .join(' ');
  }
  return 'Catalogue request failed.';
}

export async function argentApi<T>(
  fetcher: typeof fetch,
  path: string,
  init?: RequestInit,
): Promise<T> {
  let response: Response;
  try {
    response = await fetcher(
      new URL(path, env.ARGENT_API_BASE_URL ?? 'http://127.0.0.1:8000'),
      {
        ...init,
        signal: AbortSignal.timeout(8000),
      },
    );
  } catch {
    throw new CatalogueApiError(503, 'The catalogue API is unavailable.');
  }
  if (!response.ok) {
    const body: unknown = await response.json().catch(() => null);
    throw new CatalogueApiError(response.status, messageFrom(body));
  }
  return (response.status === 204 ? undefined : await response.json()) as T;
}

export function catalogueApi<T>(
  fetcher: typeof fetch,
  path: string,
  init?: RequestInit,
): Promise<T> {
  return argentApi<T>(fetcher, `/catalogue/${path}`, init);
}

export function cataloguePageError(cause: unknown): never {
  if (cause instanceof CatalogueApiError) error(cause.status, cause.message);
  throw cause;
}

export function jsonRequest(method: 'POST' | 'PUT', body: object): RequestInit {
  return {
    method,
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify(body),
  };
}

export async function references(
  fetcher: typeof fetch,
  requested: Reference[],
): Promise<References> {
  const entries = await Promise.all(
    [...new Set(requested)].map(async (resource) => {
      const result = [];
      let offset = 0;
      let page: Page;
      do {
        page = await catalogueApi<Page>(
          fetcher,
          `${resource}?limit=100&offset=${offset}`,
        );
        result.push(
          ...page.items.map((record: CatalogueRecord) => ({
            value: record.id,
            label: String(record[resources[resource].title]),
          })),
        );
        offset += page.items.length;
      } while (page.items.length === page.limit && offset < page.total);
      return [resource, result] as const;
    }),
  );
  return Object.fromEntries(entries);
}
