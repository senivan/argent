import { redirect } from '@sveltejs/kit';
import { resolve } from '$app/paths';
import { mediaApi } from '$lib/server/media';
import {
  argentApi,
  jsonRequest,
  cataloguePageError,
} from '$lib/server/catalogue';
import { allRecords, formFailure, snapshot } from '$lib/server/operations';
import type { Actions, PageServerLoad } from './$types';
type Frame = {
  id: string;
  position: string;
  roll_id: string;
  format: string | null;
  orientation: string | null;
  thumbnail_asset_id: string | null;
};
export const load: PageServerLoad = async ({ fetch, url }) => {
  try {
    const rolls = await allRecords<{ id: string; code: string }>(
      fetch,
      '/film/rolls',
    );
    const rollId = url.searchParams.get('roll') ?? '';
    return {
      rolls,
      rollId,
      offset: Math.max(0, Number(url.searchParams.get('offset') ?? 0) || 0),
      frames: rollId
        ? await mediaApi<{ items: Frame[]; total: number }>(
            fetch,
            '/frames?' +
              new URLSearchParams({
                roll_id: rollId,
                offset: url.searchParams.get('offset') ?? '0',
              }),
          )
        : { items: [], total: 0 },
      requestId: crypto.randomUUID(),
      projects: await allRecords<{ id: string; name: string }>(
        fetch,
        '/film/projects',
      ),
      archive: rollId
        ? (
            await argentApi<{
              archive: {
                id: string;
                binder_code: string;
                position: number;
              }[];
            }>(fetch, '/film/rolls/' + rollId)
          ).archive
        : [],
    };
  } catch (cause) {
    cataloguePageError(cause);
  }
};
export const actions: Actions = {
  default: async ({ fetch, request }) => {
    const form = await request.formData();
    let result: Frame;
    const v = (key: string) => String(form.get(key) ?? '');
    try {
      result = await mediaApi(
        fetch,
        '/frames',
        jsonRequest('POST', {
          request_id: v('request_id'),
          roll_id: v('roll_id'),
          position: v('position'),
          format: v('format') || null,
          orientation: v('orientation') || null,
          notes: v('notes') || null,
          project_id: v('project_id') || null,
          negative_id: v('negative_id') || null,
          exposure: v('exposure_index')
            ? { exposure_index: Number(v('exposure_index')) }
            : null,
        }),
      );
    } catch (cause) {
      return formFailure(cause, snapshot(form));
    }
    redirect(303, resolve('/photography/frames/[id]', { id: result.id }));
  },
};
