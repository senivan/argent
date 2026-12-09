import { resolve } from '$app/paths';
import { error, redirect } from '@sveltejs/kit';
import type { Spec } from '$lib/chemistry/types';
import type {
  Formulation,
  VersionSummary,
  Version,
} from '$lib/solutions/types';
import { isUuid } from '$lib/operations';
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

export const load: PageServerLoad = async ({ fetch, params, url }) => {
  if (!isUuid(params.id)) error(404, 'Formulation not found.');
  try {
    const [record, versions, products] = await Promise.all([
      argentApi<Formulation>(fetch, `/chemistry/formulations/${params.id}`),
      allRecords<VersionSummary>(
        fetch,
        `/chemistry/formulations/${params.id}/versions`,
      ),
      url.searchParams.has('publish')
        ? allRecords<Spec>(fetch, '/chemistry/products')
        : [],
    ]);
    return {
      record,
      versions,
      products,
      publish: url.searchParams.has('publish'),
      requestId: crypto.randomUUID(),
    };
  } catch (cause) {
    cataloguePageError(cause);
  }
};

export const actions: Actions = {
  default: async ({ fetch, params, request }) => {
    if (!isUuid(params.id)) error(404, 'Formulation not found.');
    const form = await request.formData();
    const entry = (key: string) => optional(form, key);
    const ingredients = Array.from({ length: 40 }, (_, i) => ({
      product_id: entry(`product_${i}`),
      unit: entry(`unit_${i}`),
      quantity: entry(`quantity_${i}`),
      measure: entry(`measure_${i}`) ?? 'fixed',
      instruction: entry(`instruction_${i}`),
    })).filter(
      (step) =>
        step.product_id || step.quantity || step.unit || step.instruction,
    );
    const sources = Array.from({ length: 10 }, (_, i) => ({
      citation: entry(`citation_${i}`),
      url: entry(`source_${i}`),
    })).filter((entry) => entry.citation || entry.url);
    let version: Version;
    try {
      version = await argentApi<Version>(
        fetch,
        `/chemistry/formulations/${params.id}/versions`,
        jsonRequest('POST', {
          request_id: formValue(form, 'request_id'),
          ingredients,
          sources,
          output_product_id: entry('output_product_id'),
          target_quantity: entry('target_quantity'),
          target_unit: entry('target_unit'),
          method: entry('method'),
          ratio_first: entry('ratio_first'),
          ratio_second: entry('ratio_second'),
          preparation_notes: entry('preparation_notes'),
          revision_notes: entry('revision_notes'),
          constraints: entry('constraints'),
          minimum_temperature_c: entry('minimum_temperature_c'),
          maximum_temperature_c: entry('maximum_temperature_c'),
        }),
      );
    } catch (cause) {
      return formFailure(cause, snapshot(form));
    }
    redirect(303, resolve('/chemistry/versions/[id]', { id: version.id }));
  },
};
