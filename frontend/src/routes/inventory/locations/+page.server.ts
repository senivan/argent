import { resolve } from '$app/paths';
import { error, redirect } from '@sveltejs/kit';
import { isUuid } from '$lib/operations';
import type { Location } from '$lib/operations';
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
  const id = url.searchParams.get('edit');
  try {
    const locations = await allRecords<Location>(fetch, '/inventory/locations');
    return {
      locations,
      selected: locations.find((location) => location.id === id) ?? null,
    };
  } catch (cause) {
    cataloguePageError(cause);
  }
};

export const actions: Actions = {
  default: async ({ fetch, request }) => {
    const data = await request.formData();
    const value = (key: string) => formValue(data, key);
    const id = value('id');
    if (id && !isUuid(id)) error(400, 'Invalid location.');
    try {
      await argentApi(
        fetch,
        id ? `/inventory/locations/${id}` : '/inventory/locations',
        jsonRequest(id ? 'PUT' : 'POST', {
          code: value('code'),
          name: value('name'),
          parent_id: value('parent_id') || null,
          location_type: value('location_type'),
          notes: value('notes') || null,
          active: value('active') === 'true',
        }),
      );
    } catch (cause) {
      return formFailure(cause, snapshot(data));
    }
    redirect(303, resolve('/inventory/locations'));
  },
};
