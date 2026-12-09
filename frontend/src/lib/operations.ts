export const orderStatus: Record<string, string> = {
  draft: 'Draft',
  ordered: 'Ordered',
  partially_received: 'Partially received',
  received: 'Received',
  cancelled: 'Cancelled',
};

export const paymentStatus: Record<string, string> = {
  unpaid: 'Unpaid',
  partially_paid: 'Partially paid',
  paid: 'Paid',
  refunded: 'Refunded',
};

export const movementTypes: Record<string, string> = {
  receipt: 'Receipt',
  transfer: 'Transfer',
  consumption: 'Consumption',
  disposal: 'Disposal',
  adjustment: 'Adjustment',
  reversal: 'Reversal',
};

export type Location = {
  id: string;
  code: string;
  name: string;
  parent_id: string | null;
  location_type: string;
  notes: string | null;
  active: boolean;
};

export type ProductChoice = {
  id: string;
  name: string;
  unit: string;
  active: boolean;
  tracking_policy: string;
};

export type OrderSummary = {
  id: string;
  reference: string;
  supplier_id: string;
  supplier_name: string;
  status: string;
  payment_status: string;
  order_date: string;
  expected_delivery_date: string | null;
  external_reference: string | null;
  currency: string;
  shipping_cost: string;
  discount: string;
  other_charges: string;
  notes: string | null;
};

export type OrderLine = {
  id: string;
  product_id: string;
  product_name: string;
  unit: string;
  ordered_quantity: string;
  cancelled_quantity: string;
  received_quantity: string;
  accepted_quantity: string;
  rejected_quantity: string;
  outstanding_quantity: string;
  unit_price: string;
  unit_discount: string;
  tracking_policy: string;
  notes: string | null;
};

export type Receipt = {
  id: string;
  order_id: string;
  received_at: string;
  actor: string;
  notes: string | null;
  items: Array<{
    id: string;
    lot_id: string | null;
    film_roll_count: number;
    chemical_stock: boolean;
    order_item_id: string;
    received_quantity: string;
    accepted_quantity: string;
    rejected_quantity: string;
    destination_id: string | null;
    manufacturer_lot_code: string | null;
    expiration_date: string | null;
  }>;
};

export type Order = OrderSummary & {
  goods_total: string;
  order_total: string;
  items: OrderLine[];
  receipts: Receipt[];
};

export type Lot = {
  id: string;
  product_id: string;
  product_name: string;
  unit: string;
  manufacturer_lot_code: string | null;
  expiration_date: string | null;
  acquired_on: string;
  initial_quantity: string;
  unit_cost: string | null;
  currency: string | null;
  tracking_policy: string;
  receipt_item_id: string | null;
};

export type Balance = Lot & {
  prepared_solution: boolean;
  balance_unit: string;
  pending_individual: boolean;
  roll_film: boolean;
  location_id: string;
  location_code: string;
  location_name: string;
  quantity: string;
  available_quantity: string;
};

export type Movement = {
  id: string;
  product_name: string;
  product_id: string;
  lot_id: string;
  unit: string;
  quantity: string;
  source_id: string | null;
  destination_id: string | null;
  kind: string;
  occurred_at: string;
  operation_type: string;
  operation_id: string;
  actor: string;
  reason: string;
  notes: string | null;
  reverses_id: string | null;
  reversed_by_id: string | null;
};

export type Expense = {
  key: string;
  label: string;
  currency: string;
  goods: string;
  shipping: string | null;
  discounts: string | null;
  other_charges: string | null;
  total: string;
};

export function decimal(value: string | null): string {
  if (value === null) return 'Unknown';
  return value.includes('.')
    ? value.replace(/0+$/, '').replace(/\.$/, '')
    : value;
}

export function locationLabel(location: Location): string {
  return `${location.code} · ${location.name}`;
}

export function isUuid(value: string | null): value is string {
  return (
    value !== null && /^[a-f\d]{8}(?:-[a-f\d]{4}){3}-[a-f\d]{12}$/i.test(value)
  );
}
