import type { Page } from '$lib/catalogue';
import type { OrderSummary } from '$lib/operations';
import {
  argentApi,
  cataloguePageError,
  references,
} from '$lib/server/catalogue';
import { pageQuery } from '$lib/server/operations';
import type { PageServerLoad } from './$types';

export const load: PageServerLoad = async ({ fetch, url }) => {
  const query = pageQuery(url, ['q', 'status', 'supplier_id']);
  try {
    const [orders, choices] = await Promise.all([
      argentApi<Page<OrderSummary>>(fetch, `/procurement/orders?${query}`),
      references(fetch, ['suppliers']),
    ]);
    return {
      orders,
      suppliers: choices.suppliers ?? [],
      filters: Object.fromEntries(query),
    };
  } catch (cause) {
    cataloguePageError(cause);
  }
};
