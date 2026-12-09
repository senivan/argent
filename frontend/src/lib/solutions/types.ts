export type Choice = { id: string; name: string; unit: string };
export type Formulation = {
  id: string;
  name: string;
  purpose: string;
  description: string | null;
  latest_revision: number | null;
};
export type Source = { citation: string; url: string | null };
export type VersionSummary = {
  id: string;
  formulation_id: string;
  revision: number;
  published_at: string;
  published_by: string;
  target_quantity: string;
  target_unit: string;
  revision_notes: string | null;
};
export type Ingredient = {
  id: string;
  position: number;
  product_id: string;
  product_name: string;
  unit: string;
  measure: 'fixed' | 'top_up_to_final_volume';
  quantity: string | null;
  instruction: string | null;
};
export type Version = VersionSummary & {
  formulation_name: string;
  purpose: string;
  output_product_id: string;
  output_product_name: string;
  method: string;
  ratio_first: string | null;
  ratio_second: string | null;
  sources: Source[];
  preparation_notes: string;
  constraints: string | null;
  minimum_temperature_c: string | null;
  maximum_temperature_c: string | null;
  ingredients: Ingredient[];
};
export type Calculated = {
  requested_quantity: string;
  unit: string;
  ingredients: Ingredient[];
};
export type Solution = {
  lot_id: string;
  version_id: string;
  formulation_id: string;
  formulation_name: string;
  purpose: string;
  unit: string;
  prepared_at: string;
  container_code: string | null;
  location_code: string | null;
  condition: string;
  remaining_quantity: string;
  available: boolean;
};
export type SolutionDetail = Solution & {
  operator: string;
  role: string;
  requested_quantity: string;
  final_quantity: string;
  final_basis: string;
  initial_container_id: string;
  initial_location_id: string;
  temperature_c: string | null;
  deviations: string | null;
  notes: string | null;
  opened_on: string | null;
  expiration_date: string | null;
  expiration_guidance: string | null;
  expiration_source: string | null;
  capacity_basis: string;
  capacity_unit: string | null;
  capacity_limit: string | null;
  capacity_definition: string | null;
  capacity_source: string | null;
  capacity_total_used: string;
  remaining_capacity_estimate: string | null;
  use_count: number;
  uses_without_capacity_amount: number;
  ingredients: {
    id: string;
    ingredient_id: string;
    lot_id: string;
    source_id: string;
    unit: string;
    quantity: string;
    movement_id: string;
  }[];
  events: {
    id: string;
    action: string;
    occurred_at: string;
    actor: string;
    quantity: string | null;
    final_quantity: string | null;
    capacity_used: string | null;
    related_lot_id: string | null;
    from_container_id: string | null;
    to_container_id: string | null;
    from_location_id: string | null;
    to_location_id: string | null;
    opened_on: string | null;
    condition: string | null;
    reason: string | null;
    notes: string | null;
  }[];
};

export const methodLabels: Record<string, string> = {
  measured_ingredients: 'Measured ingredients',
  kit: 'Processing kit',
  raw_reagents: 'Raw reagents',
  concentrate_to_water: 'Concentrate to water',
  concentrate_to_final_volume: 'Concentrate to final volume',
};

export const unitLabels: Record<string, string> = {
  area_cm2: 'cm² of film',
  film_equivalent: 'film equivalents',
};
