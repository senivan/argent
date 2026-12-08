import { randomUUID } from 'node:crypto';
import { resolve } from '$app/paths';
import { error, redirect } from '@sveltejs/kit';
import { isUuid } from '$lib/operations';
import type { Location, Lot, Movement } from '$lib/operations';
import {
  argentApi,
  cataloguePageError,
  jsonRequest,
} from '$lib/server/catalogue';
import {
  allRecords,
  formFailure,
  formValue,
  snapshot,
} from '$lib/server/operations';
import type { Actions, PageServerLoad } from './$types';

export const load: PageServerLoad = async ({ fetch, url }) => {
  const id = url.searchParams.get('lot_id');
  if (!isUuid(id)) error(404, 'Inventory lot not found.');
  try {
    const [lot, locations] = await Promise.all([
      argentApi<Lot>(fetch, `/inventory/lots/${id}`),
      allRecords<Location>(fetch, '/inventory/locations'),
    ]);
    return {
      lot,
      locations,
      source: url.searchParams.get('source_id'),
      requestId: randomUUID(),
    };
  } catch (cause) {
    cataloguePageError(cause);
  }
};

export const actions: Actions = {
  default: async ({ fetch, request }) => {
    const data = await request.formData();
    const value = (key: string) => formValue(data, key);
    let movement: Movement;
    try {
      movement = await argentApi<Movement>(
        fetch,
        '/inventory/movements',
        jsonRequest('POST', {
          lot_id: value('lot_id'),
          request_id: value('request_id'),
          kind: value('kind'),
          quantity: value('quantity'),
          unit: value('unit'),
          source_id: value('source_id') || null,
          destination_id: value('destination_id') || null,
          reason: value('reason'),
          notes: value('notes') || null,
          actor: value('actor') || 'local-operator',
        }),
      );
    } catch (cause) {
      return formFailure(cause, snapshot(data));
    }
    redirect(303, resolve(`/inventory/movements?lot_id=${movement.lot_id}`));
  },
};
