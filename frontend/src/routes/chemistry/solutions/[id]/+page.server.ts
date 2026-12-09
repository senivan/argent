import { resolve } from '$app/paths';
import { error, redirect } from '@sveltejs/kit';
import type { Container } from '$lib/chemistry/types';
import type { Location } from '$lib/operations';
import { isUuid } from '$lib/operations';
import type {
  Calculated,
  Solution,
  SolutionDetail,
} from '$lib/solutions/types';
import {
  argentApi,
  cataloguePageError,
  jsonRequest,
} from '$lib/server/catalogue';
import { optional } from '$lib/server/film';
import {
  allRecords,
  formFailure,
  formValue,
  snapshot,
} from '$lib/server/operations';
import type { Actions, PageServerLoad } from './$types';

export const load: PageServerLoad = async ({ fetch, params }) => {
  if (!isUuid(params.id)) error(404, 'Prepared solution not found.');
  try {
    const [solution, containers, locations, solutions] = await Promise.all([
      argentApi<SolutionDetail>(fetch, `/chemistry/solutions/${params.id}`),
      allRecords<Container>(fetch, '/chemistry/containers'),
      allRecords<Location>(fetch, '/inventory/locations'),
      allRecords<Solution>(fetch, '/chemistry/solutions?active_only=true'),
    ]);
    const planned = await argentApi<Calculated>(
      fetch,
      `/chemistry/formulation-versions/${solution.version_id}/scale`,
      jsonRequest('POST', { requested_quantity: solution.requested_quantity }),
    );
    return {
      solution,
      planned,
      containers,
      locations,
      requestId: crypto.randomUUID(),
      replenishers: solutions.filter(
        (item) =>
          item.available &&
          item.purpose === 'replenisher' &&
          item.unit === solution.unit &&
          item.lot_id !== solution.lot_id,
      ),
    };
  } catch (cause) {
    cataloguePageError(cause);
  }
};

export const actions: Actions = {
  default: async ({ fetch, params, request }) => {
    if (!isUuid(params.id)) error(404, 'Prepared solution not found.');
    const form = await request.formData();
    const action = formValue(form, 'operation');
    const entry = (key: string) => optional(form, key);
    const shared = {
      action,
      request_id: entry('request_id'),
      notes: entry('notes'),
      actor: entry('actor') ?? 'local-operator',
    };
    let details: object;
    switch (action) {
      case 'transfer':
        details = { container_id: entry('container_id') };
        break;
      case 'replenish':
        details = {
          replenisher_lot_id: entry('replenisher_lot_id'),
          quantity: entry('quantity'),
          final_quantity: entry('final_quantity'),
          reason: entry('reason'),
        };
        break;
      case 'observe':
        details = {
          opened_on: entry('opened_on'),
          condition: entry('condition'),
          reason: entry('reason'),
        };
        break;
      case 'dispose':
        details = { quantity: entry('quantity'), reason: entry('reason') };
        break;
      default:
        details = {
          quantity: entry('quantity'),
          capacity_used: entry('capacity_used'),
          reason: entry('reason'),
        };
    }
    try {
      await argentApi(
        fetch,
        `/chemistry/solutions/${params.id}/operations`,
        jsonRequest('POST', { ...shared, ...details }),
      );
    } catch (cause) {
      return formFailure(cause, snapshot(form));
    }
    redirect(
      303,
      resolve('/chemistry/solutions/[id]?saved=1', { id: params.id }),
    );
  },
};
