import { error } from '@sveltejs/kit';
import { knownResource, resources } from '$lib/catalogue';
import type { Page, Reference } from '$lib/catalogue';
import {
  catalogueApi,
  cataloguePageError,
  references,
} from '$lib/server/catalogue';
import type { PageServerLoad } from './$types';

export const load: PageServerLoad = async ({ params, url, fetch }) => {
  const resource = params.resource;
  if (!knownResource(resource)) error(404, 'Catalogue section not found.');
  const config = resources[resource];
  const q = url.searchParams.get('q')?.trim() ?? '';
  const rawOffset = Number(url.searchParams.get('offset'));
  const offset =
    Number.isSafeInteger(rawOffset) && rawOffset >= 0 ? rawOffset : 0;
  const barcode =
    resource === 'products' ? url.searchParams.get('barcode') : null;
  const query = new URLSearchParams({ limit: '25', offset: String(offset) });
  if (q) query.set('q', q);
  const filterValues: Record<string, string> = {};
  const refs: Reference[] = [];
  for (const field of config.filters) {
    const value = url.searchParams.get(field.name);
    if (value) {
      query.set(field.name, value);
      filterValues[field.name] = value;
    }
    if (field.reference) refs.push(field.reference);
  }
  try {
    const [page, choices] = await Promise.all([
      catalogueApi<Page>(fetch, `${resource}?${query}`),
      references(fetch, refs),
    ]);
    return { resource, page, choices, filterValues, q, barcode };
  } catch (cause) {
    cataloguePageError(cause);
  }
};
