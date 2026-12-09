import type { Page } from '$lib/catalogue';
import type { Container, Spec, Substance } from '$lib/chemistry/types';
import { decimal, type Balance, type Location } from '$lib/operations';
import { argentApi, cataloguePageError } from '$lib/server/catalogue';
import { allRecords, pageQuery } from '$lib/server/operations';
import type { PageServerLoad } from './$types';

export const load: PageServerLoad = async ({ fetch, url }) => {
  const requested = url.searchParams.get('view');
  const view =
    requested === 'stock' ||
    requested === 'containers' ||
    requested === 'substances'
      ? requested
      : 'products';
  const query = pageQuery(
    url,
    view === 'stock'
      ? ['location_id', 'product_id']
      : view === 'containers'
        ? ['location_id']
        : ['q'],
  );
  try {
    const locations =
      view === 'stock' || view === 'containers'
        ? await allRecords<Location>(fetch, '/inventory/locations')
        : [];
    const filters = Object.fromEntries(query);
    switch (view) {
      case 'products': {
        const response = await argentApi<Page<Spec>>(
          fetch,
          `/chemistry/products?${query}`,
        );
        return {
          view: 'products' as const,
          locations,
          filters,
          ...response,
          rows: response.items.map((item) => ({
            id: item.product_id,
            key: item.product_id,
            title: item.product_name,
            first: item.form,
            second: item.role,
            third: item.supplied_quantity
              ? `${item.supplied_quantity} ${item.supplied_unit}`
              : item.components.length
                ? `${item.components.length} components`
                : 'Unknown',
          })),
        };
      }
      case 'substances': {
        const response = await argentApi<Page<Substance>>(
          fetch,
          `/chemistry/substances?${query}`,
        );
        return {
          view: 'substances' as const,
          locations,
          filters,
          ...response,
          rows: response.items.map((item) => ({
            id: item.id,
            key: item.id,
            title: item.name,
            first: item.formula ?? 'Unknown',
            second:
              item.identifiers
                .map((value) => `${value.namespace} ${value.value}`)
                .join(', ') || 'Unknown',
            third: item.hydrate_form ?? 'Unknown',
          })),
        };
      }
      case 'stock': {
        const response = await argentApi<Page<Balance>>(
          fetch,
          `/chemistry/stock?${query}`,
        );
        return {
          view: 'stock' as const,
          locations,
          filters,
          ...response,
          rows: response.items.map((item) => ({
            id: item.id,
            key: `${item.id}:${item.location_id}`,
            title: item.product_name,
            first: `${item.manufacturer_lot_code ?? 'Batch unknown'} · ${item.id.slice(0, 8)}`,
            second: `${item.location_code} · ${item.location_name}`,
            third: `${decimal(item.available_quantity)} ${item.balance_unit}`,
          })),
        };
      }
      case 'containers': {
        const response = await argentApi<Page<Container>>(
          fetch,
          `/chemistry/containers?${query}`,
        );
        return {
          view: 'containers' as const,
          locations,
          filters,
          ...response,
          rows: response.items.map((item) => ({
            id: item.id,
            key: item.id,
            title: item.code,
            first: item.location_code,
            second: item.product_name ?? 'Unassigned',
            third:
              item.quantity === null
                ? '—'
                : `${decimal(item.quantity)} ${item.unit}`,
          })),
        };
      }
    }
  } catch (cause) {
    cataloguePageError(cause);
  }
};
