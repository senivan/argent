import { randomUUID } from 'node:crypto';
import { resolve } from '$app/paths';
import { error, redirect } from '@sveltejs/kit';
import { isUuid } from '$lib/operations';
import type { Location, Order } from '$lib/operations';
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

function requireId(id: string): string {
  if (!isUuid(id)) error(404, 'Purchase order not found.');
  return id;
}

export const load: PageServerLoad = async ({ fetch, params, url }) => {
  const id = requireId(params.id);
  try {
    const [order, locations] = await Promise.all([
      argentApi<Order>(fetch, `/procurement/orders/${id}`),
      allRecords<Location>(fetch, '/inventory/locations'),
    ]);
    return {
      order,
      locations,
      requestId: randomUUID(),
      scanned: url.searchParams.get('scanned'),
    };
  } catch (cause) {
    cataloguePageError(cause);
  }
};

export const actions: Actions = {
  transition: async ({ fetch, params, request }) => {
    const id = requireId(params.id);
    const data = await request.formData();
    const transition = formValue(data, 'transition');
    if (transition !== 'place' && transition !== 'cancel')
      error(400, 'Unknown order action.');
    try {
      await argentApi(fetch, `/procurement/orders/${id}/${transition}`, {
        method: 'POST',
      });
    } catch (cause) {
      return formFailure(cause);
    }
    redirect(303, resolve('/procurement/[id]', { id }));
  },
  payment: async ({ fetch, params, request }) => {
    const id = requireId(params.id);
    const data = await request.formData();
    try {
      await argentApi(
        fetch,
        `/procurement/orders/${id}/payment`,
        jsonRequest('PUT', {
          payment_status: formValue(data, 'payment_status'),
        }),
      );
    } catch (cause) {
      return formFailure(cause);
    }
    redirect(303, resolve('/procurement/[id]', { id }));
  },
  cancellation: async ({ fetch, params, request }) => {
    const id = requireId(params.id);
    const data = await request.formData();
    const item = formValue(data, 'order_item_id');
    if (!isUuid(item)) error(400, 'Invalid order item.');
    try {
      await argentApi(
        fetch,
        `/procurement/orders/${id}/items/${item}/cancellation`,
        jsonRequest('PUT', {
          cancelled_quantity: formValue(data, 'cancelled_quantity'),
        }),
      );
    } catch (cause) {
      return formFailure(cause);
    }
    redirect(303, resolve('/procurement/[id]', { id }));
  },
  receive: async ({ fetch, params, request }) => {
    const id = requireId(params.id);
    const data = await request.formData();
    const value = (key: string) => formValue(data, key);
    const positions = [...new Set(data.getAll('item').map(String))].slice(
      0,
      100,
    );
    try {
      await argentApi(
        fetch,
        `/procurement/orders/${id}/receipts`,
        jsonRequest('POST', {
          request_id: value('request_id'),
          received_at: value('received_at') || null,
          notes: value('notes') || null,
          actor: value('actor') || 'local-operator',
          items: positions
            .filter((key) => value(`received-${key}`))
            .map((key) => ({
              order_item_id: value(`order-item-${key}`),
              unit: value(`unit-${key}`),
              received_quantity: value(`received-${key}`),
              accepted_quantity:
                value(`accepted-${key}`) || value(`received-${key}`),
              rejected_quantity: value(`rejected-${key}`) || '0',
              destination_id: value(`destination-${key}`) || null,
              manufacturer_lot_code: value(`lot-${key}`) || null,
              expiration_date: value(`expires-${key}`) || null,
            })),
        }),
      );
    } catch (cause) {
      return formFailure(cause, snapshot(data));
    }
    redirect(303, resolve('/procurement/[id]#receipts', { id }));
  },
};
