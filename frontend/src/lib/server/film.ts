import type { CatalogueRecord } from '$lib/catalogue';
import { formValue, allRecords } from '$lib/server/operations';
import type { Container } from '$lib/film/types';

export const optional = (form: FormData, key: string) =>
  formValue(form, key) || null;
export const integer = (form: FormData, key: string) => {
  const value = optional(form, key);
  return value === null ? null : Number(value);
};
export const placed = (form: FormData) => ({
  location_id: optional(form, 'location_id'),
  container_id: optional(form, 'container_id'),
});

export async function filmProducts(fetcher: typeof fetch) {
  const products = await allRecords<CatalogueRecord>(
    fetcher,
    '/catalogue/products?active=true&tracking_policy=individual',
  );
  return products
    .filter(
      (product) =>
        product.film && (product.film as { format: string }).format !== 'sheet',
    )
    .map((product) => ({
      id: product.id,
      name: String(product.name),
      format: (product.film as { format: string }).format,
    }));
}

export function compatibleContainers(
  containers: Container[],
  format?: string,
  rollId?: string,
) {
  return containers.filter(
    (container) =>
      container.active &&
      (!format || container.formats.includes(format)) &&
      (container.occupants.length < container.capacity ||
        container.occupants.some((item) => item.id === rollId)),
  );
}

export function utcTime(form: FormData, key: string) {
  const value = optional(form, key);
  return value && /^\d{4}-\d\d-\d\dT\d\d:\d\d$/.test(value)
    ? `${value}:00Z`
    : value;
}
