import { env } from '$env/dynamic/private';
import type { Page } from '$lib/catalogue';
import type { Balance, OrderSummary } from '$lib/operations';
import { argentApi } from '$lib/server/catalogue';
import { isBackendHealthy } from '$lib/server/health';
import type { PageServerLoad } from './$types';

export const load: PageServerLoad = async ({ fetch, setHeaders }) => {
  setHeaders({ 'cache-control': 'no-store' });
  const [health, ordered, partial, stock, queued, loaded, available] =
    await Promise.allSettled([
      isBackendHealthy(
        fetch,
        env.ARGENT_API_BASE_URL ?? 'http://127.0.0.1:8000',
      ),
      argentApi<Page<OrderSummary>>(
        fetch,
        '/procurement/orders?status=ordered&limit=3',
      ),
      argentApi<Page<OrderSummary>>(
        fetch,
        '/procurement/orders?status=partially_received&limit=3',
      ),
      argentApi<Page<Balance>>(fetch, '/inventory/balances?limit=1'),
      argentApi<Page>(fetch, '/film/rolls?queue=true&limit=1'),
      argentApi<Page>(fetch, '/film/rolls?state=loaded&limit=1'),
      argentApi<Page>(fetch, '/film/rolls?available=true&limit=1'),
    ]);
  return {
    backendHealthy: health.status === 'fulfilled' && health.value,
    incoming:
      ordered.status === 'fulfilled' && partial.status === 'fulfilled'
        ? {
            ordered: ordered.value.total,
            partial: partial.value.total,
            items: [...ordered.value.items, ...partial.value.items]
              .sort((first, second) =>
                second.order_date.localeCompare(first.order_date),
              )
              .slice(0, 3),
          }
        : null,
    balances: stock.status === 'fulfilled' ? stock.value.total : null,
    film: {
      queued: queued.status === 'fulfilled' ? queued.value.total : null,
      loaded: loaded.status === 'fulfilled' ? loaded.value.total : null,
      available:
        available.status === 'fulfilled' ? available.value.total : null,
    },
  };
};
