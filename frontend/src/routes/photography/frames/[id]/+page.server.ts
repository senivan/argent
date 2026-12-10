import { mediaApi, mediaFetch } from '$lib/server/media';
import { jsonRequest, cataloguePageError } from '$lib/server/catalogue';
import { formFailure } from '$lib/server/operations';
import type { Actions, PageServerLoad } from './$types';
type Asset = {
  id: string;
  immich_asset_id: string | null;
  role: string;
  original_filename: string;
  file_format: string | null;
  checksum: string | null;
  state: string;
  error: string | null;
  detached_at: string | null;
  details: Record<string, unknown>;
  ingested_at: string;
};
type Frame = {
  id: string;
  roll_id: string;
  position: string;
  format: string | null;
  orientation: string | null;
  notes: string | null;
  project_id: string | null;
  negative_id: string | null;
  exposure: Record<string, unknown> | null;
  assets: Asset[];
};
export const load: PageServerLoad = async ({ fetch, params }) => {
  try {
    return {
      frame: await mediaApi<Frame>(fetch, '/frames/' + params.id),
      requestId: crypto.randomUUID(),
    };
  } catch (cause) {
    cataloguePageError(cause);
  }
};
export const actions: Actions = {
  associate: async ({ fetch, params, request }) => {
    const form = await request.formData();
    try {
      await mediaApi(
        fetch,
        '/assets',
        jsonRequest('POST', {
          request_id: String(form.get('request_id')),
          frame_id: params.id,
          immich_asset_id: String(form.get('asset_id')),
          role: String(form.get('role')),
        }),
      );
      return { success: true };
    } catch (cause) {
      return formFailure(cause, {});
    }
  },
  upload: async ({ fetch, params, request }) => {
    const form = await request.formData();
    try {
      const file = form.get('file');
      if (!(file instanceof File) || !file.size)
        return { error: 'Select an original file.' };
      const created = String(form.get('created_at') ?? '');
      const modified = String(form.get('modified_at') ?? '');
      if (!created || !modified)
        return {
          error:
            'Record the reported file creation and modification timestamps.',
        };
      const asset = await mediaApi<Asset>(
        fetch,
        '/ingestions',
        jsonRequest('POST', {
          request_id: String(form.get('request_id')),
          frame_id: params.id,
          role: String(form.get('role')),
          filename: file.name,
          file_created_at: new Date(created).toISOString(),
          file_modified_at: new Date(modified).toISOString(),
        }),
      );
      await mediaFetch(fetch, '/ingestions/' + asset.id + '/content', {
        method: 'PUT',
        body: file.stream(),
        duplex: 'half',
      } as RequestInit);
      const result = await mediaApi<Asset>(
        fetch,
        '/ingestions/' + asset.id + '/retry',
        { method: 'POST' },
      );
      return {
        success: result.state === 'verified',
        error: result.error ?? undefined,
      };
    } catch (cause) {
      return formFailure(cause, {});
    }
  },
  retry: async ({ fetch, request }) => {
    const form = await request.formData();
    try {
      const result = await mediaApi<Asset>(
        fetch,
        '/ingestions/' + String(form.get('id')) + '/retry',
        { method: 'POST' },
      );
      return {
        success: result.state === 'verified',
        error: result.error ?? undefined,
      };
    } catch (cause) {
      return formFailure(cause, {});
    }
  },
  detach: async ({ fetch, request }) => {
    const form = await request.formData();
    try {
      await mediaApi(fetch, '/assets/' + String(form.get('id')) + '/detach', {
        method: 'POST',
      });
      return { success: true };
    } catch (cause) {
      return formFailure(cause, {});
    }
  },
};
