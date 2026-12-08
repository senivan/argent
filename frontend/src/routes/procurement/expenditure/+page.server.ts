import type { Expense } from '$lib/operations';
import { argentApi, cataloguePageError } from '$lib/server/catalogue';
import type { PageServerLoad } from './$types';

export const load: PageServerLoad = async ({ fetch, url }) => {
  const group = url.searchParams.get('group') || 'supplier';
  const start = url.searchParams.get('start') || '';
  const end = url.searchParams.get('end') || '';
  const query = new URLSearchParams({ group });
  if (start) query.set('start', start);
  if (end) query.set('end', end);
  try {
    return {
      expenses: await argentApi<Expense[]>(
        fetch,
        `/procurement/expenditure?${query}`,
      ),
      group,
      start,
      end,
    };
  } catch (cause) {
    cataloguePageError(cause);
  }
};
