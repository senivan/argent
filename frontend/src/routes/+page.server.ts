import { env } from '$env/dynamic/private';
import { isBackendHealthy } from '$lib/server/health';
import type { PageServerLoad } from './$types';

export const load: PageServerLoad = async ({ fetch, setHeaders }) => {
  setHeaders({ 'cache-control': 'no-store' });
  return {
    backendHealthy: await isBackendHealthy(
      fetch,
      env.ARGENT_API_BASE_URL ?? 'http://127.0.0.1:8000',
    ),
  };
};
