import {
  argentApi,
  cataloguePageError,
  jsonRequest,
} from '$lib/server/catalogue';
import { formFailure, snapshot } from '$lib/server/operations';
import type { Actions, PageServerLoad } from './$types';
type Event = {
  id: string;
  at: string;
  action: string;
  step: number | null;
  notes: string | null;
  deviation: string | null;
  temperature_c: string | null;
  solution_id?: string;
  agitation: boolean;
  outcome?: string;
  warnings?: string[];
};
type Step = {
  name: string;
  duration_seconds: string | null;
  temperature_c: string | null;
  transition: string | null;
  agitation: { interval_seconds?: string; instructions?: string } | null;
};
type Batch = {
  id: string;
  code: string;
  status: string;
  plan: {
    roll_ids: string[];
    operator: string;
    notes: string | null;
    planned_at: string | null;
  };
  recipe: { name: string; steps: Step[] };
  events: Event[];
};
export const load: PageServerLoad = async ({ fetch, params }) => {
  try {
    return {
      batch: await argentApi<Batch>(fetch, '/development-batches/' + params.id),
      requestId: crypto.randomUUID(),
    };
  } catch (cause) {
    cataloguePageError(cause);
  }
};
export const actions: Actions = {
  default: async ({ fetch, params, request }) => {
    const form = await request.formData();
    const value = (key: string) => String(form.get(key) ?? '');
    try {
      await argentApi(
        fetch,
        '/development-batches/' + params.id + '/actions',
        jsonRequest('POST', {
          request_id: value('request_id'),
          action: value('action'),
          step: value('step') === '' ? null : Number(value('step')),
          temperature_c: value('temperature_c') || null,
          occurred_at: value('occurred_at')
            ? new Date(value('occurred_at')).toISOString()
            : null,
          agitation: form.has('agitation'),
          notes: value('notes') || null,
          deviation: value('deviation') || null,
          outcome: value('outcome') || null,
          acknowledge_warnings: form.has('acknowledge_warnings'),
        }),
      );
      return { success: true };
    } catch (cause) {
      return formFailure(cause, snapshot(form));
    }
  },
};
