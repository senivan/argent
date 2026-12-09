import { resolve } from '$app/paths';
import { error, redirect } from '@sveltejs/kit';
import type { CatalogueRecord } from '$lib/catalogue';
import type {
  ChemicalLot,
  Container,
  Spec,
  Substance,
  Unpack,
} from '$lib/chemistry/types';
import { isUuid, type Location } from '$lib/operations';
import {
  argentApi,
  CatalogueApiError,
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

function route(resource: string, id: string) {
  if (
    resource !== 'products' &&
    resource !== 'substances' &&
    resource !== 'containers' &&
    resource !== 'lots'
  )
    error(404, 'Chemistry record type not found.');
  if (!isUuid(id) && (id !== 'new' || resource === 'lots'))
    error(404, 'Chemistry record not found.');
  return resource;
}

export const load: PageServerLoad = async ({ fetch, params, url }) => {
  const resource = route(params.resource, params.id);
  const id = params.id;
  const editing = id === 'new' || url.searchParams.has('edit');
  const shared = { resource, id, editing, requestId: crypto.randomUUID() };
  try {
    if (resource === 'lots') {
      const [lot, containers, spec] = await Promise.all([
        argentApi<ChemicalLot>(fetch, `/chemistry/lots/${id}`),
        allRecords<Container>(fetch, '/chemistry/containers'),
        allRecords<Spec>(fetch, '/chemistry/products'),
      ]);
      const docs =
        spec.find((item) => item.product_id === lot.product_id) ?? null;
      return { ...shared, resource: 'lots' as const, lot, containers, docs };
    }
    if (resource === 'containers') {
      const [container, locations] = await Promise.all([
        id === 'new'
          ? null
          : argentApi<Container>(fetch, `/chemistry/containers/${id}`),
        editing ? allRecords<Location>(fetch, '/inventory/locations') : [],
      ]);
      return {
        ...shared,
        resource: 'containers' as const,
        container,
        locations,
      };
    }
    if (resource === 'substances') {
      const substance =
        id === 'new'
          ? null
          : await argentApi<Substance>(fetch, `/chemistry/substances/${id}`);
      return { ...shared, resource: 'substances' as const, substance };
    }
    const [spec, products, choices, substances] = await Promise.all([
      id === 'new'
        ? null
        : argentApi<Spec>(fetch, `/chemistry/products/${id}`).catch(
            (cause: unknown) => {
              if (cause instanceof CatalogueApiError && cause.status === 404)
                return null;
              throw cause;
            },
          ),
      allRecords<CatalogueRecord>(
        fetch,
        '/catalogue/products?tracking_policy=quantity_based',
      ),
      allRecords<Spec>(fetch, '/chemistry/products'),
      allRecords<Substance>(fetch, '/chemistry/substances'),
    ]);
    const product = products.find((item) => item.id === id);
    if (id !== 'new' && !product)
      error(404, 'Catalogue product is unavailable for chemistry.');
    return {
      ...shared,
      resource: 'products' as const,
      spec,
      substances,
      choices: choices.filter((item) => item.form !== 'processing_kit'),
      products: products
        .filter(
          (item) =>
            !item.film &&
            ['package', 'g', 'kg', 'mL', 'L'].includes(String(item.unit)),
        )
        .map((item) => ({
          id: item.id,
          name: String(item.name),
          unit: String(item.unit),
        })),
      productName: product ? String(product.name) : null,
      editing: editing || !spec,
    };
  } catch (cause) {
    cataloguePageError(cause);
  }
};

function repeated<T>(form: FormData, read: (index: number) => T | null): T[] {
  return Array.from({ length: 40 }, (_, index) => read(index)).filter(
    (item): item is T => item !== null,
  );
}

export const actions: Actions = {
  default: async ({ fetch, request, params }) => {
    const resource = route(params.resource, params.id);
    const form = await request.formData();
    const action = formValue(form, 'operation');
    const entry = (name: string) => optional(form, name);
    const documents = {
      sds_url: entry('sds_url'),
      technical_url: entry('technical_url'),
    };
    const notes = entry('notes');
    const requestId = entry('request_id');
    let target = params.id;
    let endpoint = `/chemistry/${resource}/${target}`;
    let method: 'POST' | 'PUT' = target === 'new' ? 'POST' : 'PUT';
    let payload: object;
    if (resource === 'products') {
      if (target === 'new') target = formValue(form, 'product_id');
      if (!isUuid(target)) error(422, 'Select a catalogue product.');
      endpoint = `/chemistry/products/${target}`;
      method = 'PUT';
      payload = {
        ...documents,
        notes,
        form: entry('form'),
        role: entry('role'),
        substance_id: entry('substance_id'),
        supplied_quantity: entry('supplied_quantity'),
        supplied_unit: entry('supplied_unit'),
        storage_requirements: entry('storage_requirements'),
        components: repeated(form, (i) => {
          const product_id = entry(`component_product_${i}`);
          const label = entry(`component_label_${i}`);
          const quantity = entry(`component_quantity_${i}`);
          const unit = entry(`component_unit_${i}`);
          return product_id || label || quantity || unit
            ? { product_id, label, quantity, unit }
            : null;
        }),
        ingredients: repeated(form, (i) => {
          const substance_id = entry(`ingredient_substance_${i}`);
          const source_url = entry(`ingredient_source_${i}`);
          const reported_amount = entry(`ingredient_amount_${i}`);
          return substance_id || source_url || reported_amount
            ? { substance_id, source_url, reported_amount }
            : null;
        }),
      };
    } else if (resource === 'substances') {
      if (target === 'new') endpoint = '/chemistry/substances';
      payload = {
        ...documents,
        notes,
        name: entry('name'),
        formula: entry('formula'),
        hydrate_form: entry('hydrate_form'),
        molar_mass_g_mol: entry('molar_mass_g_mol'),
        purity_percent: entry('purity_percent'),
        identifiers: repeated(form, (i) => {
          const namespace = entry(`identifier_namespace_${i}`);
          const value = entry(`identifier_value_${i}`);
          return namespace || value ? { namespace, value } : null;
        }),
      };
    } else if (resource === 'containers') {
      if (target === 'new') endpoint = '/chemistry/containers';
      payload = {
        code: entry('code'),
        location_id: entry('location_id'),
        capacity_ml: entry('capacity_ml'),
        material: entry('material'),
        protection: entry('protection'),
        protection_source_url: entry('protection_source_url'),
        active: entry('active') !== 'false',
        notes,
      };
    } else if (action === 'unpack') {
      endpoint += '/unpack';
      method = 'POST';
      payload = {
        request_id: requestId,
        source_id: entry('source_id'),
        package_count: entry('package_count'),
        notes,
      };
    } else if (action === 'reverse') {
      const key = entry('unpack_id');
      if (!isUuid(key)) error(422, 'Select a package registration.');
      endpoint = `/chemistry/unpacks/${key}/reverse`;
      method = 'POST';
      payload = { request_id: requestId, reason: entry('reason'), notes };
    } else {
      payload = {
        ...documents,
        request_id: requestId,
        notes,
        opened_on: entry('opened_on'),
        expiration_date: entry('expiration_date'),
        manufacturer_lot_code: entry('manufacturer_lot_code'),
        condition: entry('condition'),
        container_id: entry('container_id'),
        storage_requirements: entry('storage_requirements'),
        concentration_value: entry('concentration_value'),
        concentration_unit: entry('concentration_unit'),
      };
    }

    try {
      const record = await argentApi<{ id?: string } | Unpack>(
        fetch,
        endpoint,
        jsonRequest(method, payload),
      );
      if (target === 'new' && record.id) target = record.id;
      if (action === 'reverse' && 'parent_lot_id' in record)
        target = record.parent_lot_id;
    } catch (cause) {
      return formFailure(cause, snapshot(form));
    }
    redirect(
      303,
      resolve('/chemistry/[resource]/[id]?saved=1', { resource, id: target }),
    );
  },
};
