from enum import StrEnum


class TrackingPolicy(StrEnum):
    INDIVIDUAL = "individual"
    QUANTITY = "quantity_based"
    NON_INVENTORIED = "non_inventoried"


class FilmType(StrEnum):
    MONOCHROME_NEGATIVE = "monochrome_negative"
    COLOUR_NEGATIVE = "colour_negative"
    COLOUR_REVERSAL = "colour_reversal"
    MONOCHROME_REVERSAL = "monochrome_reversal"
    OTHER = "other"


class FilmFormat(StrEnum):
    FILM_135 = "135"
    FILM_120 = "120"
    FILM_127 = "127"
    SHEET = "sheet"
    OTHER = "other"


class IdentifierType(StrEnum):
    EAN_8 = "ean_8"
    EAN_13 = "ean_13"
    UPC_A = "upc_a"
    GTIN_14 = "gtin_14"
    MANUFACTURER_SKU = "manufacturer_sku"
    RETAILER_SKU = "retailer_sku"
    INTERNAL = "internal"


class Availability(StrEnum):
    IN_STOCK = "in_stock"
    OUT_OF_STOCK = "out_of_stock"
    BACKORDER = "backorder"
    PREORDER = "preorder"
    DISCONTINUED = "discontinued"


BARCODE_TYPES = {
    8: IdentifierType.EAN_8,
    12: IdentifierType.UPC_A,
    13: IdentifierType.EAN_13,
    14: IdentifierType.GTIN_14,
}


def parse_barcode(value: str) -> tuple[IdentifierType, str]:
    kind = BARCODE_TYPES.get(len(value))
    if kind is None or not value.isascii() or not value.isdecimal():
        raise ValueError("Enter an 8-, 12-, 13- or 14-digit barcode.")
    weighted_sum = sum(
        int(digit) * (3 if index % 2 == 0 else 1)
        for index, digit in enumerate(reversed(value[:-1]))
    )
    if (-weighted_sum) % 10 != int(value[-1]):
        raise ValueError("Barcode check digit is invalid.")
    return kind, value.zfill(14)
