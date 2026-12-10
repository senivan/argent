import { mediaApi } from '$lib/server/media';
import { cataloguePageError } from '$lib/server/catalogue';
import type { PageServerLoad } from './$types';
export const load: PageServerLoad = async ({ fetch }) => {
  try {
    return {
      diagnostics: await mediaApi<{
        configured: boolean;
        reachable: boolean;
        version?: string;
        contract?: string;
        error?: string;
        upload_supported: boolean;
      }>(fetch, '/integration'),
    };
  } catch (cause) {
    cataloguePageError(cause);
  }
};
