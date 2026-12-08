import type { Page } from '$lib/catalogue';
import type { Balance, Location, ProductChoice } from '$lib/operations';
import { argentApi, cataloguePageError } from '$lib/server/catalogue';
import { allRecords, pageQuery } from '$lib/server/operations';
import type { PageServerLoad } from './$types';

export const load: PageServerLoad = async ({ fetch, url }) => {
  const query = pageQuery(url, ['product_id', 'location_id']);
  try {
    const [balances, locations, products] = await Promise.all([
      argentApi<Page<Balance>>(fetch, `/inventory/balances?${query}`),
      allRecords<Location>(fetch, '/inventory/locations'),
      allRecords<ProductChoice>(fetch, '/catalogue/products'),
    ]);
    return {
      balances,
      locations,
      products,
      filters: Object.fromEntries(query),
    };
  } catch (cause) {
    cataloguePageError(cause);
  }
};
