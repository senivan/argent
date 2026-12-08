import { resolve } from '$app/paths';
import { error, redirect } from '@sveltejs/kit';
import { isUuid } from '$lib/operations';
import type { Receipt } from '$lib/operations';
import { argentApi, cataloguePageError } from '$lib/server/catalogue';
import type { PageServerLoad } from './$types';

export const load: PageServerLoad = async ({ fetch, params }) => {
  if (!isUuid(params.id)) error(404, 'Receipt not found.');
  let receipt: Receipt;
  try {
    receipt = await argentApi<Receipt>(
      fetch,
      `/procurement/receipts/${params.id}`,
    );
  } catch (cause) {
    cataloguePageError(cause);
  }
  redirect(
    303,
    resolve(`/procurement/[id]#receipt-${receipt.id}`, {
      id: receipt.order_id,
    }),
  );
};
