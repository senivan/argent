import { resolve } from '$app/paths';
import { error, redirect } from '@sveltejs/kit';
import type { CatalogueRecord } from '$lib/catalogue';
import type {
  Binder,
  Container,
  Equipment,
  Project,
  Sleeve,
} from '$lib/film/types';
import type { Location } from '$lib/operations';
import {
  argentApi,
  cataloguePageError,
  jsonRequest,
} from '$lib/server/catalogue';
import { integer, optional } from '$lib/server/film';
import {
  allRecords,
  formFailure,
  formValue,
  snapshot,
} from '$lib/server/operations';
import type { Actions, PageServerLoad } from './$types';

const sections = [
  'cameras',
  'equipment',
  'storage',
  'projects',
  'archive',
] as const;
type Section = (typeof sections)[number];
function known(section: string): Section {
  if (!sections.includes(section as Section))
    error(404, 'Laboratory section not found.');
  return section as Section;
}

export const load: PageServerLoad = async ({ params, fetch, url }) => {
  const section = known(params.section);
  try {
    const [
      equipment,
      containers,
      projects,
      binders,
      sleeves,
      locations,
      products,
    ] = await Promise.all([
      section === 'cameras' || section === 'equipment'
        ? allRecords<Equipment>(fetch, '/film/equipment')
        : [],
      section === 'storage'
        ? allRecords<Container>(fetch, '/film/containers')
        : [],
      section === 'projects'
        ? allRecords<Project>(fetch, '/film/projects')
        : [],
      section === 'archive' ? allRecords<Binder>(fetch, '/film/binders') : [],
      section === 'archive' ? allRecords<Sleeve>(fetch, '/film/sleeves') : [],
      section !== 'projects'
        ? allRecords<Location>(fetch, '/inventory/locations')
        : [],
      ['equipment', 'cameras', 'archive'].includes(section)
        ? allRecords<CatalogueRecord>(fetch, '/catalogue/products')
        : [],
    ]);
    return {
      section,
      equipment:
        section === 'cameras'
          ? equipment.filter((item) => item.category === 'camera')
          : equipment,
      containers,
      projects,
      binders,
      sleeves,
      locations,
      products: products.map((item) => ({
        id: item.id,
        name: String(item.name),
      })),
      prefillLot: url.searchParams.get('lot_id'),
      prefillProduct: url.searchParams.get('product_id'),
    };
  } catch (cause) {
    cataloguePageError(cause);
  }
};

export const actions: Actions = {
  default: async ({ params, fetch, request }) => {
    const section = known(params.section);
    const form = await request.formData();
    const notes = optional(form, 'notes');
    const code = optional(form, 'code');
    const location_id = optional(form, 'location_id');
    const product_id = optional(form, 'product_id');
    const formats = form.getAll('formats').map(String);
    const key = formValue(form, 'record_id');
    const active = formValue(form, 'active') !== 'false';
    let resource: string;
    let payload: object;
    switch (section) {
      case 'cameras':
      case 'equipment': {
        resource = 'equipment';
        const category =
          section === 'cameras' ? 'camera' : formValue(form, 'category');
        payload = {
          code,
          location_id,
          product_id,
          category,
          notes,
          lot_id: optional(form, 'lot_id'),
          manufacturer: optional(form, 'manufacturer'),
          model: optional(form, 'model'),
          acquired_on: optional(form, 'acquired_on'),
          serial_number: optional(form, 'serial_number'),
          status: formValue(form, 'status'),
          camera:
            category === 'camera'
              ? {
                  formats,
                  lens_mount: optional(form, 'lens_mount'),
                  fixed_lens: optional(form, 'fixed_lens'),
                  notes: optional(form, 'camera_notes'),
                }
              : null,
        };
        break;
      }
      case 'storage':
        resource = 'containers';
        payload = {
          code,
          location_id,
          formats,
          kind: formValue(form, 'kind'),
          capacity: integer(form, 'capacity'),
          active,
          light_protection: formValue(form, 'light_protection'),
          moisture_barrier: formValue(form, 'moisture_barrier'),
          mechanical_protection: formValue(form, 'mechanical_protection'),
          protection_notes: optional(form, 'protection_notes'),
        };
        break;
      case 'projects':
        resource = 'projects';
        payload = {
          name: optional(form, 'name'),
          description: notes,
          start_on: optional(form, 'start_on'),
          end_on: optional(form, 'end_on'),
          active,
        };
        break;
      case 'archive':
        if (formValue(form, 'resource') === 'sleeves') {
          resource = 'sleeves';
          payload = {
            binder_id: optional(form, 'binder_id'),
            position: integer(form, 'position'),
            format: optional(form, 'format'),
            product_id,
            notes,
          };
        } else {
          resource = 'binders';
          payload = { code, location_id, formats, notes };
        }
        break;
    }
    try {
      await argentApi(
        fetch,
        `/film/${resource}${key ? `/${encodeURIComponent(key)}` : ''}`,
        jsonRequest(key ? 'PUT' : 'POST', payload),
      );
    } catch (cause) {
      return formFailure(cause, {
        ...snapshot(form),
        formats: formats.join(','),
      });
    }
    redirect(303, resolve('/film/lab/[section]?saved=1', { section }));
  },
};
