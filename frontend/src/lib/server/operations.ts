import { fail } from '@sveltejs/kit';
import type { Page } from '$lib/catalogue';
import { argentApi, CatalogueApiError } from '$lib/server/catalogue';

export async function allRecords<T>(
  fetcher: typeof fetch,
  path: string,
): Promise<T[]> {
  const result: T[] = [];
  const url = new URL(path, 'http://argent.invalid');
  url.searchParams.set('limit', '100');
  for (;;) {
    url.searchParams.set('offset', String(result.length));
    const page = await argentApi<Page<T>>(
      fetcher,
      `${url.pathname}?${url.searchParams}`,
    );
    result.push(...page.items);
    if (page.items.length < page.limit || result.length >= page.total)
      return result;
  }
}

export function formValue(data: FormData, key: string): string {
  return String(data.get(key) ?? '').trim();
}

export function formFailure(cause: unknown, values?: Record<string, string>) {
  if (cause instanceof CatalogueApiError)
    return fail(cause.status, { error: cause.message, values });
  throw cause;
}

export function snapshot(data: FormData): Record<string, string> {
  return Object.fromEntries(
    [...data].filter(
      (entry): entry is [string, string] => typeof entry[1] === 'string',
    ),
  );
}

export function pageQuery(
  url: URL,
  fields: string[],
  limit = 25,
): URLSearchParams {
  const query = new URLSearchParams({ limit: String(limit) });
  for (const field of [...fields, 'offset']) {
    const value = url.searchParams.get(field);
    if (value) query.set(field, value);
  }
  return query;
}
