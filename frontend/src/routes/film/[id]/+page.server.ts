import { resolve } from '$app/paths';
import { redirect } from '@sveltejs/kit';
import type { Location } from '$lib/operations';
import type {
  Container,
  Equipment,
  Project,
  RollDetail,
  Sleeve,
} from '$lib/film/types';
import {
  argentApi,
  cataloguePageError,
  jsonRequest,
} from '$lib/server/catalogue';
import {
  compatibleContainers,
  integer,
  optional,
  placed,
  utcTime,
} from '$lib/server/film';
import {
  allRecords,
  formFailure,
  formValue,
  snapshot,
} from '$lib/server/operations';
import type { Actions, PageServerLoad } from './$types';

export const load: PageServerLoad = async ({ fetch, params, url }) => {
  try {
    const [roll, locations, containers, cameras, projects, sleeves] =
      await Promise.all([
        argentApi<RollDetail>(
          fetch,
          `/film/rolls/${encodeURIComponent(params.id)}`,
        ),
        allRecords<Location>(fetch, '/inventory/locations'),
        allRecords<Container>(fetch, '/film/containers'),
        allRecords<Equipment>(fetch, '/film/equipment?category=camera'),
        allRecords<Project>(fetch, '/film/projects'),
        allRecords<Sleeve>(fetch, '/film/sleeves'),
      ]);
    return {
      roll,
      now: new Date().toISOString(),
      requestId: crypto.randomUUID(),
      camera: url.searchParams.get('load_camera'),
      locations: locations.filter((location) => location.active),
      containers: compatibleContainers(containers, roll.format, roll.id).filter(
        (container) =>
          locations.some(
            (location) =>
              location.id === container.location_id && location.active,
          ),
      ),
      cameras: cameras.filter(
        (camera) =>
          camera.status === 'operational' &&
          !camera.loaded_roll_id &&
          camera.camera?.formats.includes(roll.format),
      ),
      projects: projects.filter((project) => project.active),
      sleeves: sleeves.filter(
        (sleeve) => sleeve.format === roll.format && !sleeve.roll_ids.length,
      ),
    };
  } catch (cause) {
    cataloguePageError(cause);
  }
};

export const actions: Actions = {
  default: async ({ fetch, params, request }) => {
    const form = await request.formData();
    const action = formValue(form, 'operation');
    const shared = {
      action,
      request_id: formValue(form, 'request_id'),
      notes: optional(form, 'notes'),
      actor: optional(form, 'actor') ?? 'local-operator',
    };
    let details: object;
    switch (action) {
      case 'store':
        details = { placement: placed(form) };
        break;
      case 'load':
        details = {
          camera_id: optional(form, 'camera_id'),
          intended_ei: integer(form, 'intended_ei'),
          project_id: optional(form, 'project_id'),
        };
        break;
      case 'finish':
        details = {
          result: optional(form, 'result'),
          actual_ei: integer(form, 'actual_ei'),
          started_at: utcTime(form, 'started_at'),
          ended_at: utcTime(form, 'ended_at'),
          exposed_frames: integer(form, 'exposed_frames'),
          intention: optional(form, 'intention'),
          placement: placed(form),
        };
        break;
      case 'queue':
        details = { priority: integer(form, 'priority') ?? 0 };
        break;
      case 'develop':
        details = {
          laboratory: optional(form, 'laboratory'),
          developed_on: optional(form, 'developed_on'),
          process: optional(form, 'process'),
          developer: optional(form, 'developer'),
          duration_seconds: integer(form, 'duration_seconds'),
          temperature_c: optional(form, 'temperature_c'),
        };
        break;
      case 'archive':
        details = {
          positions: [
            {
              sleeve_id: optional(form, 'sleeve_id'),
              strip_start: integer(form, 'strip_start'),
              strip_end: integer(form, 'strip_end'),
              frame_start: integer(form, 'frame_start'),
              frame_end: integer(form, 'frame_end'),
            },
          ],
        };
        break;
      case 'correct':
        details = {
          state: optional(form, 'state'),
          reason: optional(form, 'reason'),
        };
        break;
      default:
        details = {};
    }
    try {
      await argentApi<RollDetail>(
        fetch,
        `/film/rolls/${encodeURIComponent(params.id)}/operations`,
        jsonRequest('POST', { ...shared, ...details }),
      );
    } catch (cause) {
      return formFailure(cause, snapshot(form));
    }
    redirect(
      303,
      resolve(`/film/[id]?saved=${encodeURIComponent(action)}`, {
        id: params.id,
      }),
    );
  },
};
