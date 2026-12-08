export type CatalogueRecord = {
  id: string;
  [key: string]: unknown;
};

export type Page<T = CatalogueRecord> = {
  items: T[];
  total: number;
  limit: number;
  offset: number;
};

export type Choice = { value: string; label: string };
export type Reference =
  'manufacturers' | 'suppliers' | 'categories' | 'products' | 'film-stocks';

export type Field = {
  name: string;
  label: string;
  type?: 'textarea' | 'url' | 'email' | 'tel' | 'number';
  options?: Choice[];
  reference?: Reference;
  required?: boolean;
  initial?: string;
  step?: string;
  min?: number;
  hint?: string;
  readOnlyOnEdit?: boolean;
};

type ResourceConfig = {
  label: string;
  singular: string;
  title: string;
  fields: Field[];
  filters?: Field[];
  summary: string[];
};

const choices = (values: Record<string, string>): Choice[] =>
  Object.entries(values).map(([value, label]) => ({ value, label }));

const active: Field = {
  name: 'active',
  label: 'Status',
  required: true,
  initial: 'true',
  options: choices({ true: 'Active', false: 'Inactive' }),
};
const name: Field = { name: 'name', label: 'Name', required: true };
const slug: Field = {
  name: 'slug',
  label: 'Slug',
  required: true,
  hint: 'Lowercase letters, numbers and hyphens.',
};
const notes: Field = { name: 'notes', label: 'Notes', type: 'textarea' };
const website: Field = { name: 'website', label: 'Website', type: 'url' };
const country: Field = {
  name: 'country',
  label: 'Country code',
  hint: 'Two uppercase letters.',
};
const manufacturer: Field = {
  name: 'manufacturer_id',
  label: 'Manufacturer',
  reference: 'manufacturers',
};
const category: Field = {
  name: 'category_id',
  label: 'Category',
  reference: 'categories',
  required: true,
};
const parentCategory: Field = {
  name: 'parent_id',
  label: 'Parent category',
  reference: 'categories',
};
const supplier: Field = {
  name: 'supplier_id',
  label: 'Supplier',
  reference: 'suppliers',
  required: true,
  readOnlyOnEdit: true,
};
const listingProduct: Field = {
  name: 'product_id',
  label: 'Product',
  reference: 'products',
  required: true,
  readOnlyOnEdit: true,
};
const tracking: Field = {
  name: 'tracking_policy',
  label: 'Tracking policy',
  required: true,
  options: choices({
    individual: 'Individual',
    quantity_based: 'Quantity-based',
    non_inventoried: 'Non-inventoried',
  }),
};
const filmStock: Field = {
  name: 'film_stock_id',
  label: 'Film stock',
  reference: 'film-stocks',
};
const availability: Field = {
  name: 'availability',
  label: 'Last observed availability',
  options: choices({
    in_stock: 'In stock',
    out_of_stock: 'Out of stock',
    backorder: 'Backorder',
    preorder: 'Preorder',
    discontinued: 'Discontinued',
  }),
};

export const resources = {
  products: {
    label: 'Products',
    singular: 'product',
    title: 'name',
    fields: [
      name,
      category,
      manufacturer,
      { name: 'manufacturer_sku', label: 'Primary manufacturer SKU' },
      {
        name: 'unit',
        label: 'Unit of measurement',
        required: true,
        hint: 'Enter a single unit code, such as roll or mL.',
      },
      tracking,
      active,
      { name: 'description', label: 'Description', type: 'textarea' },
    ],
    filters: [category, manufacturer, filmStock, tracking, active],
    summary: ['manufacturer_id', 'category_id', 'manufacturer_sku', 'active'],
  },
  manufacturers: {
    label: 'Manufacturers',
    singular: 'manufacturer',
    title: 'name',
    fields: [name, slug, country, website, active, notes],
    filters: [active],
    summary: ['country', 'active'],
  },
  suppliers: {
    label: 'Suppliers',
    singular: 'supplier',
    title: 'name',
    fields: [
      name,
      website,
      { name: 'contact_name', label: 'Contact name' },
      { name: 'contact_email', label: 'Contact email', type: 'email' },
      { name: 'contact_phone', label: 'Contact phone', type: 'tel' },
      country,
      {
        name: 'default_currency',
        label: 'Default currency',
        hint: 'Three uppercase letters.',
      },
      active,
      notes,
    ],
    filters: [active],
    summary: ['country', 'default_currency', 'active'],
  },
  categories: {
    label: 'Categories',
    singular: 'category',
    title: 'name',
    fields: [name, slug, parentCategory],
    filters: [parentCategory],
    summary: ['parent_id', 'slug'],
  },
  'film-stocks': {
    label: 'Film stocks',
    singular: 'film stock',
    title: 'commercial_name',
    fields: [
      { name: 'commercial_name', label: 'Commercial name', required: true },
      { ...manufacturer, required: true },
      { name: 'nominal_iso', label: 'Nominal ISO', type: 'number', min: 1 },
      {
        name: 'film_type',
        label: 'Film type',
        required: true,
        options: choices({
          monochrome_negative: 'Monochrome negative',
          colour_negative: 'Colour negative',
          colour_reversal: 'Colour reversal',
          monochrome_reversal: 'Monochrome reversal',
          other: 'Other',
        }),
      },
      { name: 'nominal_process', label: 'Nominal development process' },
      {
        name: 'technical_documentation_url',
        label: 'Technical documentation URL',
        type: 'url',
      },
      notes,
    ],
    filters: [manufacturer],
    summary: ['manufacturer_id', 'film_type', 'nominal_iso'],
  },
  'supplier-products': {
    label: 'Supplier listings',
    singular: 'supplier listing',
    title: 'product_id',
    fields: [
      supplier,
      listingProduct,
      { name: 'supplier_sku', label: 'Supplier SKU' },
      { name: 'product_url', label: 'Product URL', type: 'url' },
      {
        name: 'last_price',
        label: 'Last observed price',
        type: 'number',
        min: 0,
        step: '0.0001',
      },
      {
        name: 'currency',
        label: 'Observed price currency',
        hint: 'Three uppercase letters.',
      },
      availability,
      {
        name: 'observed_at',
        label: 'Observation timestamp',
        hint: 'Use ISO 8601 with a timezone, for example 2026-01-01T12:00:00Z.',
      },
    ],
    filters: [supplier, listingProduct, availability],
    summary: [
      'supplier_id',
      'supplier_sku',
      'last_price',
      'currency',
      'availability',
    ],
  },
} satisfies Record<string, ResourceConfig>;

export type Resource = keyof typeof resources;
export type References = Partial<Record<Reference, Choice[]>>;

export const resourceKeys = Object.keys(resources) as Resource[];

export function knownResource(value: string): value is Resource {
  return Object.hasOwn(resources, value);
}

export const filmFields: Field[] = [
  filmStock,
  {
    name: 'format',
    label: 'Format',
    options: [
      { value: '135', label: '135' },
      { value: '120', label: '120' },
      { value: '127', label: '127' },
      { value: 'sheet', label: 'Sheet film' },
      { value: 'other', label: 'Other' },
    ],
  },
  { name: 'exposure_count', label: 'Exposure count', type: 'number', min: 1 },
  {
    name: 'length_mm',
    label: 'Physical length (mm)',
    type: 'number',
    min: 0.001,
    step: '0.001',
  },
  {
    name: 'package_count',
    label: 'Rolls or sheets per retail package',
    type: 'number',
    min: 1,
  },
  { name: 'packaging_notes', label: 'Packaging notes', type: 'textarea' },
];

export const identifierChoices = choices({
  ean_8: 'EAN-8',
  ean_13: 'EAN-13',
  upc_a: 'UPC-A',
  gtin_14: 'GTIN-14',
  manufacturer_sku: 'Manufacturer SKU',
  retailer_sku: 'Retailer SKU',
  internal: 'Internal identifier',
});

export type BarcodeKind = 'ean_8' | 'ean_13' | 'upc_a' | 'gtin_14';
export type ProductSuggestion = {
  name: string;
  brand: string | null;
  source_name: string;
  source_url: string;
  film: {
    format: string;
    nominal_iso: number;
    nominal_process: string;
    exposure_count: number | null;
    manufacturer_sku: string;
    technical_documentation_url: string;
  } | null;
};

export type BarcodeLookup =
  | {
      status: 'resolved';
      barcode: string;
      kind: BarcodeKind;
      product: CatalogueRecord;
    }
  | { status: 'unresolved'; barcode: string; kind: BarcodeKind }
  | {
      status: 'suggested';
      barcode: string;
      kind: BarcodeKind;
      suggestion: ProductSuggestion;
    };

export type Identifier = {
  id: string;
  kind: string;
  namespace: string;
  value: string;
  is_primary: boolean;
};

export function barcodeKind(value: string): BarcodeKind | undefined {
  if (!/^\d+$/.test(value)) return;
  switch (value.length) {
    case 8:
      return 'ean_8';
    case 12:
      return 'upc_a';
    case 13:
      return 'ean_13';
    case 14:
      return 'gtin_14';
  }
}

export function recordTitle(
  resource: Resource,
  record: CatalogueRecord,
  refs: References,
): string {
  if (resource === 'supplier-products') {
    return (
      refs.products?.find((choice) => choice.value === record.product_id)
        ?.label ?? String(record.product_id)
    );
  }
  return String(record[resources[resource].title]);
}

export function fieldText(
  field: Field,
  value: unknown,
  refs: References,
): string {
  if (value === null || value === undefined) return '';
  const text = String(value);
  const options = field.reference ? refs[field.reference] : field.options;
  return options?.find((choice) => choice.value === text)?.label ?? text;
}

export function cataloguePayload(
  resource: Resource,
  form: Record<string, string>,
) {
  const payload = Object.fromEntries(
    resources[resource].fields.map((field) => {
      const value = form[field.name]?.trim() ?? '';
      return [
        field.name,
        field.name === 'active' ? value === 'true' : value || null,
      ];
    }),
  );
  if (resource === 'products') {
    const film = Object.fromEntries(
      filmFields.map((field) => [
        field.name,
        form[`film.${field.name}`]?.trim() || null,
      ]),
    );
    return {
      ...payload,
      film: Object.values(film).some(Boolean) ? film : null,
    };
  }
  return payload;
}
