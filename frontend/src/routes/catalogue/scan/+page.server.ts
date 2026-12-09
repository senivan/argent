import { resolve } from '$app/paths';
import { fail, redirect } from '@sveltejs/kit';
import { barcodeKind } from '$lib/catalogue';
import type { BarcodeLookup, CatalogueRecord } from '$lib/catalogue';
import { isUuid } from '$lib/operations';
import { catalogueApi, CatalogueApiError } from '$lib/server/catalogue';
import type { Actions, PageServerLoad } from './$types';

export const load: PageServerLoad = async ({ fetch, url }) => {
  const orderId = url.searchParams.get('order');
  const camera = url.searchParams.get('camera');
  const target = {
    order: isUuid(orderId) ? orderId : null,
    stock: url.searchParams.get('target') === 'stock',
    film: url.searchParams.get('target') === 'film',
    chemistry: url.searchParams.get('target') === 'chemistry',
    chemicalStock: url.searchParams.get('target') === 'chemistry-stock',
    camera: isUuid(camera) ? camera : null,
  };
  const barcode = url.searchParams.get('barcode')?.trim() ?? '';
  if (!barcode) return { barcode, target };
  if (!barcodeKind(barcode))
    return {
      barcode,
      target,
      error: 'Enter an 8-, 12-, 13- or 14-digit barcode.',
    };

  let result: BarcodeLookup;
  try {
    result = await catalogueApi<BarcodeLookup>(
      fetch,
      `barcodes/${barcode}?suggest=${!target.order && !target.stock && !target.film && !target.chemistry && !target.chemicalStock}`,
    );
  } catch (cause) {
    if (cause instanceof CatalogueApiError)
      return { barcode, target, error: cause.message };
    throw cause;
  }
  if (result.status === 'resolved') {
    if (target.order) {
      redirect(
        303,
        resolve(`/procurement/[id]?scanned=${result.product.id}#receive`, {
          id: target.order,
        }),
      );
    }
    if (target.stock) {
      redirect(303, resolve(`/inventory?product_id=${result.product.id}`));
    }
    if (target.chemicalStock) {
      redirect(
        303,
        resolve(`/chemistry?view=stock&product_id=${result.product.id}`),
      );
    }
    if (target.chemistry) {
      redirect(
        303,
        resolve('/chemistry/[resource]/[id]', {
          resource: 'products',
          id: result.product.id,
        }),
      );
    }
    if (target.film) {
      const query = new URLSearchParams({
        product_id: result.product.id,
        ...(target.camera
          ? { available: 'true', load_camera: target.camera }
          : {}),
      });
      redirect(303, resolve(`/film?${query}`));
    }
    redirect(
      303,
      resolve('/catalogue/[resource]/[id]', {
        resource: 'products',
        id: result.product.id,
      }),
    );
  }
  return {
    barcode,
    target,
    unresolved: true,
    suggestion: result.status === 'suggested' ? result.suggestion : null,
  };
};

export const actions: Actions = {
  importReference: async ({ fetch, request }) => {
    const barcode = String((await request.formData()).get('barcode') ?? '');
    if (!barcodeKind(barcode))
      return fail(422, { importError: 'Enter a valid barcode.' });
    let product: CatalogueRecord;
    try {
      product = await catalogueApi<CatalogueRecord>(
        fetch,
        `barcodes/${barcode}/import`,
        {
          method: 'POST',
        },
      );
    } catch (cause) {
      if (cause instanceof CatalogueApiError)
        return fail(cause.status, { importError: cause.message });
      throw cause;
    }
    redirect(
      303,
      resolve('/catalogue/[resource]/[id]', {
        resource: 'products',
        id: product.id,
      }),
    );
  },
};
