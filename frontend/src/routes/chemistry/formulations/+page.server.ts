import { resolve } from '$app/paths';
import { redirect } from '@sveltejs/kit';
import type { Page } from '$lib/catalogue';
import type { Formulation } from '$lib/solutions/types';
import {
  argentApi,
  cataloguePageError,
  jsonRequest,
} from '$lib/server/catalogue';
import { optional } from '$lib/server/film';
import { formFailure, pageQuery, snapshot } from '$lib/server/operations';
import type { Actions, PageServerLoad } from './$types';

export const load: PageServerLoad = async ({ fetch, url }) => {
  const query = pageQuery(url, ['q']);
  try {
    return {
      records: await argentApi<Page<Formulation>>(
        fetch,
        `/chemistry/formulations?${query}`,
      ),
      q: url.searchParams.get('q') ?? '',
      create: url.searchParams.has('create'),
    };
  } catch (cause) {
    cataloguePageError(cause);
  }
};

export const actions: Actions = {
  default: async ({ fetch, request }) => {
    const form = await request.formData();
    let item: Formulation;
    try {
      item = await argentApi<Formulation>(
        fetch,
        '/chemistry/formulations',
        jsonRequest('POST', {
          name: optional(form, 'name'),
          purpose: optional(form, 'purpose'),
          description: optional(form, 'description'),
        }),
      );
    } catch (cause) {
      return formFailure(cause, snapshot(form));
    }
    redirect(
      303,
      resolve('/chemistry/formulations/[id]?publish=1', { id: item.id }),
    );
  },
};
