import { redirect } from '@sveltejs/kit';
import { resolve } from '$app/paths';
import {
  argentApi,
  cataloguePageError,
  jsonRequest,
} from '$lib/server/catalogue';
import { formFailure, snapshot, allRecords } from '$lib/server/operations';
import type { Actions, PageServerLoad } from './$types';

type Choice = { id: string; name?: string; code?: string; state?: string };
type Version = {
  id: string;
  revision: number;
  state: string;
  content: { name: string; steps: { name: string }[] };
};
export const load: PageServerLoad = async ({ fetch, url }) => {
  try {
    const recipes = await allRecords<Choice>(fetch, '/recipes');
    const details = await Promise.all(
      recipes.map((r) =>
        argentApi<{ versions: Version[] }>(fetch, '/recipes/' + r.id),
      ),
    );
    return {
      records: await argentApi<{
        items: { id: string; code: string; status: string }[];
        total: number;
      }>(
        fetch,
        '/development-batches?' +
          new URLSearchParams({
            offset: url.searchParams.get('offset') ?? '0',
            ...(url.searchParams.has('roll_id')
              ? { roll_id: url.searchParams.get('roll_id')! }
              : {}),
          }).toString(),
      ),
      rolls: await allRecords<Choice>(fetch, '/film/rolls?queue=true'),
      equipment: await allRecords<Choice>(fetch, '/film/equipment'),
      versions: details
        .flatMap((r) => r.versions)
        .filter((v) => v.state === 'published'),
      solutions: await allRecords<{
        lot_id: string;
        formulation_name: string;
        remaining_quantity: string;
        unit: string;
        available: boolean;
      }>(fetch, '/chemistry/solutions'),
      requestId: crypto.randomUUID(),
    };
  } catch (cause) {
    cataloguePageError(cause);
  }
};
export const actions: Actions = {
  default: async ({ fetch, request }) => {
    const form = await request.formData();
    const value = (key: string) => String(form.get(key) ?? '');
    let result: { id: string };
    try {
      result = await argentApi(
        fetch,
        '/development-batches',
        jsonRequest('POST', {
          request_id: value('request_id'),
          recipe_version_id: value('recipe'),
          tank_id: value('tank'),
          operator: value('operator'),
          tank_formats: value('tank_formats')
            ? value('tank_formats')
                .split(',')
                .map((v) => v.trim())
            : [],
          tank_roll_capacity: value('tank_roll_capacity')
            ? Number(value('tank_roll_capacity'))
            : null,
          tank_constraint_source: value('tank_constraint_source') || null,
          roll_ids: form.getAll('roll'),
          equipment_ids: form.getAll('equipment'),
          assignments: Array.from({ length: 100 }, (_, i) => ({
            step: i,
            solution_id: value('solution_' + i),
            mode: value('mode_' + i) || 'reuse',
            volume_ml: value('volume_' + i),
            capacity_used: value('capacity_' + i) || null,
          })).filter((a) => a.solution_id),
          notes: value('notes') || null,
          planned_at: value('planned_at')
            ? new Date(value('planned_at')).toISOString()
            : null,
        }),
      );
    } catch (cause) {
      return formFailure(cause, snapshot(form));
    }
    redirect(303, resolve('/chemistry/batches/[id]', { id: result.id }));
  },
};
