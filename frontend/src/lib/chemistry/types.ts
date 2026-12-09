import type { Balance, Lot } from '$lib/operations';

export const forms = [
  'liquid_concentrate',
  'powder',
  'processing_kit',
  'ready_to_use',
  'raw_reagent',
  'other',
];
export const roles = [
  'developer',
  'fixer',
  'bleach',
  'stop_bath',
  'wetting_agent',
  'wash_aid',
  'reagent',
  'multiple',
  'other',
];
export const measures = ['g', 'kg', 'mL', 'L'];
export const conditions = ['unknown', 'intact', 'changed', 'damaged'];
export const concentrationUnits = [
  'g/L',
  'mol/L',
  'percent_w/w',
  'percent_w/v',
  'percent_v/v',
];

export const words = (value: string) => value.replaceAll('_', ' ');

export type Documents = {
  sds_url: string | null;
  technical_url: string | null;
};
export type Component = {
  product_id: string;
  label: string;
  quantity: string;
  unit: string;
};
export type Ingredient = {
  substance_id: string;
  source_url: string;
  reported_amount: string | null;
};
export type Identifier = { namespace: string; value: string };
export type Spec = Documents & {
  product_id: string;
  product_name: string;
  purchasing_unit: string;
  active: boolean;
  form: string;
  role: string;
  substance_id: string | null;
  supplied_quantity: string | null;
  supplied_unit: string | null;
  storage_requirements: string | null;
  notes: string | null;
  components: Component[];
  ingredients: Ingredient[];
};
export type Substance = Documents & {
  id: string;
  name: string;
  formula: string | null;
  molar_mass_g_mol: string | null;
  purity_percent: string | null;
  hydrate_form: string | null;
  identifiers: Identifier[];
  notes: string | null;
};
export type Container = {
  id: string;
  code: string;
  location_id: string;
  location_code: string;
  material: string | null;
  capacity_ml: string | null;
  protection: string | null;
  protection_source_url: string | null;
  notes: string | null;
  active: boolean;
  lot_id: string | null;
  product_name: string | null;
  quantity: string | null;
  unit: string | null;
};
export type ChemicalLot = Lot &
  Documents & {
    container_id: string | null;
    container_code: string | null;
    parent_lot_id: string | null;
    unpack_id: string | null;
    unpack_reversed: boolean;
    component_label: string | null;
    can_unpack: boolean;
    prepared_solution: boolean;
    opened_on: string | null;
    condition: string;
    storage_requirements: string | null;
    concentration_value: string | null;
    concentration_unit: string | null;
    notes: string | null;
    events: {
      id: string;
      occurred_at: string;
      action: string;
      actor: string;
      opened_on: string | null;
      expires_on: string | null;
      manufacturer_lot_code: string | null;
      condition: string;
      notes: string | null;
    }[];
    balances: Balance[];
    components: Lot[];
  };
export type Unpack = {
  id: string;
  parent_lot_id: string;
  package_count: number;
  reversed_id: string | null;
  component_lot_ids: string[];
};
