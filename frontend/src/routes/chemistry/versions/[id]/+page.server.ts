import { resolve } from '$app/paths';
import { error, redirect } from '@sveltejs/kit';
import type { Container } from '$lib/chemistry/types';
import type { Balance } from '$lib/operations';
import { isUuid } from '$lib/operations';
import type { Calculated, SolutionDetail, Version } from '$lib/solutions/types';
import {
  argentApi,
  CatalogueApiError,
  cataloguePageError,
  jsonRequest,
} from '$lib/server/catalogue';
import { optional, utcTime } from '$lib/server/film';
import {
  allRecords,
  formFailure,
  formValue,
  snapshot,
} from '$lib/server/operations';
import type { Actions, PageServerLoad } from './$types';

export const load: PageServerLoad = async ({ fetch, params, url }) => {
  if (!isUuid(params.id))
    error(404, 'Published formulation version not found.');
  const versionId = params.id;
  try {
    const version = await argentApi<Version>(
      fetch,
      `/chemistry/formulation-versions/${versionId}`,
    );
    const size = url.searchParams.get('size') ?? version.target_quantity;
    const preparing = url.searchParams.has('prepare');
    const scaled = argentApi<Calculated>(
      fetch,
      `/chemistry/formulation-versions/${versionId}/scale`,
      jsonRequest('POST', { requested_quantity: size }),
    ).catch((cause: unknown) => {
      if (cause instanceof CatalogueApiError && cause.status === 422)
        return { invalid: cause.message };
      throw cause;
    });
    const products = [
      ...new Set(version.ingredients.map((item) => item.product_id)),
    ];
    const [calculation, containers, stock] = await Promise.all([
      scaled,
      preparing ? allRecords<Container>(fetch, '/chemistry/containers') : [],
      preparing
        ? Promise.all(
            products.map((product_id) =>
              allRecords<Balance>(
                fetch,
                `/chemistry/stock?product_id=${product_id}`,
              ),
            ),
          )
        : [],
    ]);
    return {
      version,
      size,
      preparing,
      calculated: 'invalid' in calculation ? null : calculation,
      calculationError: 'invalid' in calculation ? calculation.invalid : null,
      containers: containers.filter((item) => item.active && !item.lot_id),
      stock: stock.flat().filter((item) => Number(item.available_quantity) > 0),
      requestId: crypto.randomUUID(),
    };
  } catch (cause) {
    cataloguePageError(cause);
  }
};

export const actions: Actions = {
  default: async ({ fetch, params, request }) => {
    if (!isUuid(params.id))
      error(404, 'Published formulation version not found.');
    const form = await request.formData();
    const value = (key: string) => optional(form, key);
    const ingredients = form
      .getAll('ingredient')
      .map(String)
      .map((ingredient_id) => {
        const [lot_id, source_id] = formValue(
          form,
          `lot_${ingredient_id}`,
        ).split(':');
        return {
          ingredient_id,
          lot_id,
          source_id,
          unit: value(`unit_${ingredient_id}`),
          quantity: value(`actual_${ingredient_id}`),
        };
      });
    let result: SolutionDetail;
    try {
      result = await argentApi<SolutionDetail>(
        fetch,
        '/chemistry/solutions',
        jsonRequest('POST', {
          version_id: params.id,
          request_id: value('request_id'),
          requested_quantity: value('requested_quantity'),
          final_quantity: value('final_quantity'),
          final_basis: value('final_basis'),
          prepared_at: utcTime(form, 'prepared_at'),
          actor: value('actor') ?? 'local-operator',
          temperature_c: value('temperature_c'),
          deviations: value('deviations'),
          notes: value('notes'),
          container_id: value('container_id'),
          ingredients,
          expiration_date: value('expiration_date'),
          expiration_guidance: value('expiration_guidance'),
          expiration_source: value('expiration_source'),
          capacity_basis: value('capacity_basis') ?? 'unknown',
          capacity_unit: value('capacity_unit'),
          capacity_limit: value('capacity_limit'),
          capacity_definition: value('capacity_definition'),
          capacity_source: value('capacity_source'),
        }),
      );
    } catch (cause) {
      return formFailure(cause, snapshot(form));
    }
    redirect(
      303,
      resolve('/chemistry/solutions/[id]?saved=1', { id: result.lot_id }),
    );
  },
};
