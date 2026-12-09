import { resolve } from '$app/paths';
import { redirect } from '@sveltejs/kit';
import type { Page } from '$lib/catalogue';
import type { Location } from '$lib/operations';
import type { Container, Project, Roll, RollDetail } from '$lib/film/types';
import {
  argentApi,
  cataloguePageError,
  jsonRequest,
} from '$lib/server/catalogue';
import {
  filmProducts,
  integer,
  optional,
  placed,
  utcTime,
} from '$lib/server/film';
import {
  allRecords,
  formFailure,
  formValue,
  pageQuery,
  snapshot,
} from '$lib/server/operations';
import type { Actions, PageServerLoad } from './$types';

export const load: PageServerLoad = async ({ fetch, url }) => {
  const view = url.searchParams.get('view');
  const camera = url.searchParams.get('load_camera');
  const query = pageQuery(url, [
    'q',
    'state',
    'lot_id',
    'product_id',
    'location_id',
    'container_id',
    'project_id',
    'camera_id',
    'available',
  ]);
  if (camera) query.set('compatible_camera_id', camera);
  if (view === 'queue') query.set('queue', 'true');
  if (view === 'fridge') query.set('refrigerator', 'true');
  try {
    const [rolls, locations, products, projects, containers] =
      await Promise.all([
        argentApi<Page<Roll>>(fetch, `/film/rolls?${query}`),
        allRecords<Location>(fetch, '/inventory/locations'),
        url.searchParams.has('register')
          ? filmProducts(fetch)
          : Promise.resolve([]),
        url.searchParams.has('register')
          ? allRecords<Project>(fetch, '/film/projects')
          : [],
        allRecords<Container>(fetch, '/film/containers'),
      ]);
    return {
      rolls,
      locations,
      products,
      projects,
      containers,
      view,
      camera,
      filters: Object.fromEntries(query),
      register: url.searchParams.has('register'),
      now: new Date().toISOString(),
      requestId: crypto.randomUUID(),
    };
  } catch (cause) {
    cataloguePageError(cause);
  }
};

export const actions: Actions = {
  register: async ({ request, fetch }) => {
    const form = await request.formData();
    const exposure = {
      ei: integer(form, 'exposure_ei'),
      started_at: utcTime(form, 'exposure_started'),
      ended_at: utcTime(form, 'exposed_at'),
      exposed_frames: integer(form, 'exposure_frames'),
      project_id: optional(form, 'exposure_project'),
      intention: optional(form, 'exposure_intention'),
    };
    let roll: RollDetail;
    try {
      roll = await argentApi<RollDetail>(
        fetch,
        '/film/rolls',
        jsonRequest('POST', {
          request_id: formValue(form, 'request_id'),
          product_id: formValue(form, 'product_id'),
          state: formValue(form, 'state'),
          acquired_on: optional(form, 'acquired_on'),
          expiration_date: optional(form, 'expiration_date'),
          exposure: Object.values(exposure).some((value) => value !== null)
            ? exposure
            : null,
          emulsion_batch: optional(form, 'emulsion_batch'),
          owner_reference: optional(form, 'owner_reference'),
          notes: optional(form, 'notes'),
          placement: placed(form),
        }),
      );
    } catch (cause) {
      return formFailure(cause, snapshot(form));
    }
    redirect(303, resolve('/film/[id]', { id: roll.id }));
  },
  materialize: async ({ request, fetch }) => {
    const form = await request.formData();
    const lot = formValue(form, 'lot_id');
    try {
      await argentApi(
        fetch,
        `/film/lots/${encodeURIComponent(lot)}/materialize`,
        jsonRequest('POST', {
          request_id: formValue(form, 'request_id'),
          rolls_per_package: integer(form, 'rolls_per_package'),
        }),
      );
    } catch (cause) {
      return formFailure(cause, snapshot(form));
    }
    redirect(303, resolve(`/film?lot_id=${encodeURIComponent(lot)}`));
  },
};
