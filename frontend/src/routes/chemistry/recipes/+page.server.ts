import {
  argentApi,
  cataloguePageError,
  jsonRequest,
} from '$lib/server/catalogue';
import { formFailure, snapshot } from '$lib/server/operations';
import type { Actions, PageServerLoad } from './$types';

type Step = Record<string, unknown> & { name: string; operation: string };
type Version = {
  id: string;
  revision: number;
  state: string;
  content: Record<string, unknown> & { name: string; steps: Step[] };
};
type Recipe = { id: string; name: string; versions: Version[] };
export const load: PageServerLoad = async ({ fetch, url }) => {
  try {
    const records = await argentApi<{
      items: { id: string; name: string }[];
      total: number;
    }>(
      fetch,
      '/recipes?' +
        new URLSearchParams({
          q: url.searchParams.get('q') ?? '',
          offset: url.searchParams.get('offset') ?? '0',
        }),
    );
    const selected = url.searchParams.get('id');
    const recipe = selected
      ? await argentApi<Recipe>(fetch, '/recipes/' + selected)
      : null;
    return { records, recipe, q: url.searchParams.get('q') ?? '' };
  } catch (cause) {
    cataloguePageError(cause);
  }
};
export const actions: Actions = {
  default: async ({ fetch, request }) => {
    const form = await request.formData();
    const value = (key: string) => String(form.get(key) ?? '');
    try {
      const action = value('action');
      if (action === 'create') {
        await argentApi(
          fetch,
          '/recipes',
          jsonRequest('POST', { name: value('name') }),
        );
      } else if (action === 'clone' || action === 'state') {
        await argentApi(
          fetch,
          '/recipes/versions/' +
            value('version') +
            '/' +
            (action === 'clone' ? 'clone' : 'state'),
          jsonRequest(
            'POST',
            action === 'clone' ? {} : { state: value('state') },
          ),
        );
      } else {
        const content = JSON.parse(value('content'));
        await argentApi(
          fetch,
          action === 'edit'
            ? '/recipes/versions/' + value('version')
            : '/recipes/' + value('recipe') + '/versions',
          jsonRequest(action === 'edit' ? 'PUT' : 'POST', content),
        );
      }
      return { success: true };
    } catch (cause) {
      return formFailure(cause, snapshot(form));
    }
  },
};
