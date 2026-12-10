import { error } from '@sveltejs/kit';
import { isUuid } from '$lib/operations';
import { mediaFetch } from '$lib/server/media';
import type { RequestHandler } from './$types';
export const GET: RequestHandler = async ({ fetch, params, url }) => {
  if (!isUuid(params.id)) error(404);
  const size =
    url.searchParams.get('size') === 'preview' ? 'preview' : 'thumbnail';
  try {
    const response = await mediaFetch(
      fetch,
      '/assets/' + params.id + '/preview?size=' + size,
    );
    return new Response(response.body, {
      headers: {
        'content-type':
          response.headers.get('content-type') ?? 'application/octet-stream',
        'cache-control': 'private, no-store',
        'x-content-type-options': 'nosniff',
      },
    });
  } catch {
    error(502, 'This authorised Immich preview is currently unavailable.');
  }
};
