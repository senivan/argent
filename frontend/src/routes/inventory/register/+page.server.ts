import { randomUUID } from 'node:crypto';
import { resolve } from '$app/paths';
import { redirect } from '@sveltejs/kit';
import type { Location, Lot, ProductChoice } from '$lib/operations';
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

export const load: PageServerLoad = async ({ fetch }) => {
  try {
    const [products, locations] = await Promise.all([
      allRecords<ProductChoice>(fetch, '/catalogue/products?active=true'),
      allRecords<Location>(fetch, '/inventory/locations?active=true'),
    ]);
    return {
      products: products.filter(
        (product) => product.tracking_policy !== 'non_inventoried',
      ),
      locations,
      requestId: randomUUID(),
      today: new Date().toISOString().slice(0, 10),
    };
  } catch (cause) {
    cataloguePageError(cause);
  }
};

export const actions: Actions = {
  default: async ({ request, fetch }) => {
    const data = await request.formData();
    const value = (key: string) => formValue(data, key);
    let lot: Lot;
    try {
      lot = await argentApi<Lot>(
        fetch,
        '/inventory/lots',
        jsonRequest('POST', {
          product_id: value('product_id'),
          quantity: value('quantity'),
          unit: value('unit'),
          destination_id: value('destination_id'),
          acquired_on: value('acquired_on'),
          manufacturer_lot_code: value('manufacturer_lot_code') || null,
          expiration_date: value('expiration_date') || null,
          unit_cost: value('unit_cost') || null,
          currency: value('currency').toUpperCase() || null,
          request_id: value('request_id'),
          notes: value('notes') || null,
          actor: value('actor') || 'local-operator',
        }),
      );
    } catch (cause) {
      return formFailure(cause, snapshot(data));
    }
    redirect(303, resolve(`/inventory?product_id=${lot.product_id}`));
  },
};
