export const states: Record<string, string> = {
  unexposed: 'Unexposed',
  loaded: 'Loaded',
  partially_exposed: 'Partially exposed',
  exposed: 'Exposed',
  awaiting_development: 'Awaiting development',
  developed: 'Developed',
  lost: 'Lost',
  discarded: 'Discarded',
};

export const formats = ['135', '120', '127', 'sheet', 'other'];
export const categories = [
  'camera',
  'lens',
  'development_tank',
  'thermometer',
  'sensor',
  'other',
];
export const containerKinds = [
  'tray_position',
  'exposed_film_pod',
  'canister',
  'other',
];
export const equipmentStatuses = ['operational', 'needs_service', 'retired'];
export const protectionStates = ['unknown', 'unverified', 'verified'];

export type Roll = {
  id: string;
  code: string;
  product_id: string;
  product_name: string;
  film_stock_id: string;
  stock_name: string;
  format: string;
  lot_id: string | null;
  state: string;
  expiration_date: string | null;
  acquired_on: string | null;
  emulsion_batch: string | null;
  owner_reference: string | null;
  notes: string | null;
  priority: number;
  exposed_at: string | null;
  location_code: string | null;
  container_code: string | null;
  camera_id: string | null;
  camera_code: string | null;
  archived: boolean;
  available: boolean;
};

export type RollDetail = Roll & {
  events: {
    id: string;
    previous_state: string | null;
    new_state: string;
    occurred_at: string;
    operation: string;
    actor: string;
    notes: string | null;
  }[];
  assignments: {
    id: string;
    camera_code: string;
    loaded_at: string;
    unloaded_at: string | null;
    intended_ei: number;
    actual_ei: number | null;
    project_name: string | null;
    notes: string | null;
  }[];
  exposures: {
    id: string;
    assignment_id: string | null;
    ei: number | null;
    started_at: string | null;
    ended_at: string | null;
    exposed_frames: number | null;
    intention: string | null;
    notes: string | null;
  }[];
  storage: {
    id: string;
    location_code: string;
    container_code: string | null;
    placed_at: string;
    removed_at: string | null;
  }[];
  development: {
    id: string;
    laboratory: string | null;
    developed_on: string | null;
    process: string | null;
    developer: string | null;
    duration_seconds: number | null;
    temperature_c: string | null;
    notes: string | null;
  }[];
  archive: {
    id: string;
    binder_code: string;
    position: number;
    location_code: string;
    strip_start: number | null;
    strip_end: number | null;
    frame_start: number | null;
    frame_end: number | null;
    archived_at: string;
    notes: string | null;
  }[];
};

export type Project = {
  id: string;
  name: string;
  description: string | null;
  start_on: string | null;
  end_on: string | null;
  active: boolean;
};
export type Equipment = {
  id: string;
  code: string;
  manufacturer: string;
  model: string;
  category: string;
  status: string;
  loaded_roll_id: string | null;
  loaded_roll_code: string | null;
  product_id: string | null;
  lot_id: string | null;
  serial_number: string | null;
  acquired_on: string | null;
  location_id: string | null;
  notes: string | null;
  camera: {
    formats: string[];
    lens_mount: string | null;
    fixed_lens: string | null;
    notes: string | null;
  } | null;
};
export type Container = {
  id: string;
  code: string;
  kind: string;
  formats: string[];
  capacity: number;
  location_id: string;
  active: boolean;
  light_protection: string;
  moisture_barrier: string;
  mechanical_protection: string;
  protection_notes: string | null;
  occupants: Pick<Roll, 'id' | 'code' | 'state'>[];
};
export type Binder = {
  id: string;
  code: string;
  formats: string[];
  location_id: string;
  notes: string | null;
};
export type Sleeve = {
  id: string;
  binder_id: string;
  binder_code: string;
  position: number;
  format: string;
  product_id: string | null;
  notes: string | null;
  roll_ids: string[];
};

export function words(value: string): string {
  return value.replaceAll('_', ' ');
}

export function place(roll: Roll): string {
  return (
    [roll.location_code, roll.container_code ?? roll.camera_code]
      .filter(Boolean)
      .join(' / ') || (roll.archived ? 'Archive sleeves' : 'Location unknown')
  );
}

export function stamp(value: string | null): string {
  return value
    ? value.replace('T', ' ').replace(/(\.\d+)?(?:Z|\+00:00)$/, ' UTC')
    : 'Unknown';
}

export function age(value: string | null, now: string): string {
  if (!value) return 'Exposure time unknown';
  const hours = Math.max(
    0,
    Math.floor((Date.parse(now) - Date.parse(value)) / 3_600_000),
  );
  const days = Math.floor(hours / 24);
  return days ? `${days} d ${hours % 24} h` : `${hours} h`;
}

export function range(start: number | null, end: number | null): string {
  if (start === null) return 'Unknown';
  return end === null || end === start ? String(start) : `${start}–${end}`;
}
