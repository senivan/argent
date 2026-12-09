import type { Page } from '$lib/catalogue';
import type { Solution } from '$lib/solutions/types';
import { argentApi, cataloguePageError } from '$lib/server/catalogue';
import { pageQuery } from '$lib/server/operations';
import type { PageServerLoad } from './$types';

export const load: PageServerLoad = async ({ fetch, url }) => {
  const query = pageQuery(url, ['active_only']);
  try {
    return {
      records: await argentApi<Page<Solution>>(
        fetch,
        `/chemistry/solutions?${query}`,
      ),
      active: url.searchParams.get('active_only') === 'true',
    };
  } catch (cause) {
    cataloguePageError(cause);
  }
};
