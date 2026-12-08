import { resolve } from '$app/paths';
import { fail, redirect } from '@sveltejs/kit';
import type { Order, ProductChoice } from '$lib/operations';
import {
  argentApi,
  CatalogueApiError,
  cataloguePageError,
  jsonRequest,
  references,
} from '$lib/server/catalogue';
import { allRecords, formValue, snapshot } from '$lib/server/operations';
import type { Actions, PageServerLoad } from './$types';

export const load: PageServerLoad = async ({ fetch }) => {
  try {
    const [choices, products] = await Promise.all([
      references(fetch, ['suppliers']),
      allRecords<ProductChoice>(fetch, '/catalogue/products?active=true'),
    ]);
    return {
      suppliers: choices.suppliers ?? [],
      products,
      today: new Date().toISOString().slice(0, 10),
    };
  } catch (cause) {
    cataloguePageError(cause);
  }
};

export const actions: Actions = {
  default: async ({ fetch, request }) => {
    const data = await request.formData();
    const value = (key: string) => formValue(data, key);
    const positions = [...new Set(data.getAll('position').map(String))].slice(
      0,
      100,
    );
    let order: Order;
    try {
      order = await argentApi<Order>(
        fetch,
        '/procurement/orders',
        jsonRequest('POST', {
          reference: value('reference') || null,
          supplier_id: value('supplier_id'),
          external_reference: value('external_reference') || null,
          order_date: value('order_date'),
          expected_delivery_date: value('expected_delivery_date') || null,
          currency: value('currency').toUpperCase(),
          shipping_cost: value('shipping_cost') || '0',
          discount: value('discount') || '0',
          other_charges: value('other_charges') || '0',
          notes: value('notes') || null,
          items: positions.map((position) => ({
            product_id: value(`product-${position}`),
            ordered_quantity: value(`quantity-${position}`),
            unit_price: value(`price-${position}`),
            unit_discount: value(`discount-${position}`) || '0',
            notes: value(`notes-${position}`) || null,
          })),
        }),
      );
    } catch (cause) {
      if (cause instanceof CatalogueApiError)
        return fail(cause.status, {
          error: cause.message,
          values: snapshot(data),
          positions,
        });
      throw cause;
    }
    redirect(303, resolve('/procurement/[id]', { id: order.id }));
  },
};
