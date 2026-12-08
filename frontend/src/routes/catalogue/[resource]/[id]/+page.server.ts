import { resolve } from '$app/paths';
import { error, fail, redirect } from '@sveltejs/kit';
import {
  barcodeKind,
  cataloguePayload,
  filmFields,
  knownResource,
  resources,
} from '$lib/catalogue';
import type { CatalogueRecord, Reference, Resource } from '$lib/catalogue';
import {
  catalogueApi,
  CatalogueApiError,
  cataloguePageError,
  jsonRequest,
  references,
} from '$lib/server/catalogue';
import type { Actions, PageServerLoad } from './$types';

function recordRoute(resource: string, id: string): Resource {
  if (!knownResource(resource)) error(404, 'Catalogue section not found.');
  if (!/^[a-f\d]{8}(?:-[a-f\d]{4}){3}-[a-f\d]{12}$/i.test(id) && id !== 'new') {
    error(404, 'Catalogue record not found.');
  }
  return resource;
}

async function formValues(request: Request): Promise<Record<string, string>> {
  const form = await request.formData();
  return Object.fromEntries(
    [...form].filter(
      (entry): entry is [string, string] => typeof entry[1] === 'string',
    ),
  );
}

function formError(cause: unknown, values: Record<string, string>) {
  if (cause instanceof CatalogueApiError)
    return fail(cause.status, { error: cause.message, values });
  throw cause;
}

export const load: PageServerLoad = async ({ params, url, fetch }) => {
  const { id } = params;
  const resource = recordRoute(params.resource, id);
  const fields = [
    ...resources[resource].fields,
    ...(resource === 'products' ? filmFields : []),
  ];
  const requested: Reference[] = fields.flatMap((field) =>
    'reference' in field && field.reference ? [field.reference] : [],
  );
  if (resource === 'products' && id !== 'new') requested.push('suppliers');
  const input =
    resource === 'products' ? url.searchParams.get('barcode') : null;
  const barcode = input && barcodeKind(input) ? input : null;
  try {
    const [record, choices] = await Promise.all([
      id === 'new'
        ? null
        : catalogueApi<CatalogueRecord>(fetch, `${resource}/${id}`),
      references(fetch, requested),
    ]);
    if (resource === 'categories' && choices.categories) {
      choices.categories = choices.categories.filter(
        (choice) => choice.value !== id,
      );
    }
    const brand =
      barcode && id === 'new'
        ? url.searchParams.get('brand')?.trim().toLowerCase()
        : null;
    const matches = brand
      ? choices.manufacturers?.filter(
          (choice) => choice.label.toLowerCase() === brand,
        )
      : null;
    return {
      resource,
      id,
      record,
      choices,
      barcode,
      suggestedName:
        barcode && id === 'new'
          ? url.searchParams.get('name')?.trim().slice(0, 200)
          : null,
      suggestedManufacturer: matches?.length === 1 ? matches[0].value : null,
      notice: url.searchParams.get('notice'),
      edit: url.searchParams.get('edit') === 'true',
    };
  } catch (cause) {
    cataloguePageError(cause);
  }
};

export const actions: Actions = {
  save: async ({ params, request, fetch }) => {
    const { id } = params;
    const resource = recordRoute(params.resource, id);
    const values = await formValues(request);
    const payload = cataloguePayload(resource, values);
    if (resource === 'products' && id === 'new' && values.barcode) {
      const kind = barcodeKind(values.barcode);
      if (!kind) return fail(422, { error: 'Enter a valid barcode.', values });
      Object.assign(payload, {
        identifiers: [{ kind, value: values.barcode }],
      });
    }
    let record: CatalogueRecord;
    try {
      record = await catalogueApi<CatalogueRecord>(
        fetch,
        id === 'new' ? resource : `${resource}/${id}`,
        jsonRequest(id === 'new' ? 'POST' : 'PUT', payload),
      );
    } catch (cause) {
      if (cause instanceof CatalogueApiError) {
        return fail(cause.status, { error: cause.message, values, edit: true });
      }
      throw cause;
    }
    redirect(
      303,
      `${resolve('/catalogue/[resource]/[id]', { resource, id: record.id })}?notice=saved`,
    );
  },
  identify: async ({ params, request, fetch }) => {
    const { id } = params;
    const resource = recordRoute(params.resource, id);
    if (resource !== 'products' || id === 'new') error(404);
    const values = await formValues(request);
    const value = (values.barcode || values.value || '').trim();
    const kind = values.barcode ? barcodeKind(value) : values.kind;
    if (!kind)
      return fail(422, {
        error: 'Choose an identifier type and enter its value.',
        values,
      });
    try {
      await catalogueApi(
        fetch,
        `products/${id}/identifiers`,
        jsonRequest('POST', {
          kind,
          value,
          supplier_id:
            kind === 'retailer_sku' ? values.supplier_id || null : null,
          namespace:
            kind === 'internal' ? values.namespace?.trim() || null : null,
        }),
      );
    } catch (cause) {
      return formError(cause, values);
    }
    redirect(
      303,
      `${resolve('/catalogue/[resource]/[id]', { resource, id })}?notice=associated`,
    );
  },
  removeIdentifier: async ({ params, request, fetch }) => {
    const { id } = params;
    const resource = recordRoute(params.resource, id);
    if (resource !== 'products' || id === 'new') error(404);
    const values = await formValues(request);
    const identifierId = values.identifier_id ?? '';
    if (!/^[a-f\d]{8}(?:-[a-f\d]{4}){3}-[a-f\d]{12}$/i.test(identifierId))
      error(404);
    try {
      await catalogueApi(fetch, `products/${id}/identifiers/${identifierId}`, {
        method: 'DELETE',
      });
    } catch (cause) {
      return formError(cause, values);
    }
    redirect(
      303,
      `${resolve('/catalogue/[resource]/[id]', { resource, id })}?notice=removed`,
    );
  },
};
