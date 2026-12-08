import { randomUUID } from 'node:crypto';
import { resolve } from '$app/paths';
import { error, redirect } from '@sveltejs/kit';
import type { Page } from '$lib/catalogue';
import { isUuid } from '$lib/operations';
import type { Location, Lot, Movement, ProductChoice } from '$lib/operations';
import {
  argentApi,
  cataloguePageError,
  jsonRequest,
} from '$lib/server/catalogue';
import {
  allRecords,
  formFailure,
  formValue,
  pageQuery,
  snapshot,
} from '$lib/server/operations';
import type { Actions, PageServerLoad } from './$types';

export const load: PageServerLoad = async ({ fetch, url }) => {
  const query = pageQuery(url, ['lot_id', 'product_id', 'location_id']);
  const lotId = query.get('lot_id');
  try {
    const [history, locations, products, lot] = await Promise.all([
      argentApi<Page<Movement>>(fetch, `/inventory/movements?${query}`),
      allRecords<Location>(fetch, '/inventory/locations'),
      allRecords<ProductChoice>(fetch, '/catalogue/products'),
      isUuid(lotId) ? argentApi<Lot>(fetch, `/inventory/lots/${lotId}`) : null,
    ]);
    return {
      history,
      locations,
      products,
      lot,
      filters: Object.fromEntries(query),
      requestId: randomUUID(),
    };
  } catch (cause) {
    cataloguePageError(cause);
  }
};

export const actions: Actions = {
  default: async ({ fetch, request, url }) => {
    const data = await request.formData();
    const value = (key: string) => formValue(data, key);
    const id = value('movement_id');
    if (!isUuid(id)) error(400, 'Invalid movement.');
    try {
      await argentApi(
        fetch,
        `/inventory/movements/${id}/reverse`,
        jsonRequest('POST', {
          request_id: value('request_id'),
          reason: value('reason'),
          actor: value('actor') || 'local-operator',
          notes: value('notes') || null,
        }),
      );
    } catch (cause) {
      return formFailure(cause, snapshot(data));
    }
    redirect(303, resolve(`/inventory/movements?${url.searchParams}`));
  },
};
