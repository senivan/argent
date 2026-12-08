import { describe, expect, it } from 'vitest';
import { barcodeKind, cataloguePayload } from './catalogue';

describe('barcode entry', () => {
  it.each([
    ['96385074', 'ean_8'],
    ['036000291452', 'upc_a'],
    ['0036000291452', 'ean_13'],
    ['00036000291452', 'gtin_14'],
    ['03600029145A', undefined],
    ['0360002', undefined],
  ])('classifies %s without dropping zeroes', (value, expected) => {
    expect(barcodeKind(value)).toBe(expected);
  });
});

describe('catalogue forms', () => {
  it('submits absent film packaging and optional values as null', () => {
    expect(
      cataloguePayload('products', { name: ' Test product ', active: 'false' }),
    ).toMatchObject({
      name: 'Test product',
      manufacturer_id: null,
      manufacturer_sku: null,
      active: false,
      film: null,
    });
  });

  it('keeps retail packaging separate and SKUs as strings', () => {
    expect(
      cataloguePayload('products', {
        name: 'Test product',
        manufacturer_sku: '0042',
        active: 'true',
        'film.film_stock_id': 'stock-id',
        'film.format': '135',
        'film.package_count': '3',
      }),
    ).toMatchObject({
      manufacturer_sku: '0042',
      active: true,
      film: {
        film_stock_id: 'stock-id',
        format: '135',
        package_count: '3',
        length_mm: null,
      },
    });
  });
});
