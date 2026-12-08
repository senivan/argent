import json
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from pydantic import HttpUrl

from argent.domain.barcode_reference import FilmReference, ProductSuggestion
from argent.domain.catalogue import FilmFormat, FilmType, parse_barcode

_AZURE_DOCUMENTATION = HttpUrl(
    "https://www.harmanphoto.co.uk/amfile/file/download/file/1969/product/2229/"
)
_FOCUS_NORDIC_FILMS = "https://www.focusnordic.com/products/films-darkroom/films/color-films/"


def _azure(
    name: str, sku: str, format: FilmFormat, source_path: str, exposures: int | None = None
) -> ProductSuggestion:
    manufacturer_name = "HARMAN Technology"
    return ProductSuggestion(
        name=name,
        brand=manufacturer_name,
        source_name="Focus Nordic",
        source_url=HttpUrl(_FOCUS_NORDIC_FILMS + source_path),
        film=FilmReference(
            manufacturer_name=manufacturer_name,
            manufacturer_aliases=(
                "harman",
                "harman photo",
                "harman technology ltd",
                "harman technology ltd.",
                "harman technology limited",
            ),
            manufacturer_slug="harman-technology",
            manufacturer_website=HttpUrl("https://www.harmanphoto.co.uk/"),
            commercial_name="HARMAN Switch Azure",
            nominal_iso=125,
            film_type=FilmType.COLOUR_NEGATIVE,
            nominal_process="C-41",
            technical_documentation_url=_AZURE_DOCUMENTATION,
            format=format,
            exposure_count=exposures,
            package_count=1,
            manufacturer_sku=sku,
        ),
    )


_FILM_REFERENCES = {
    "019498182624".zfill(14): _azure(
        "HARMAN Switch Azure 135-36",
        "1182626",
        FilmFormat.FILM_135,
        "harman-switch-azure-iso-125-135-36-exp",
        exposures=36,
    ),
    "019498182631".zfill(14): _azure(
        "HARMAN Switch Azure 120",
        "1182637",
        FilmFormat.FILM_120,
        "harman-switch-azure-iso-125-120-film",
    ),
}


def film_reference(lookup_value: str) -> ProductSuggestion | None:
    return _FILM_REFERENCES.get(lookup_value)


def lookup_upcitemdb(barcode: str, lookup_value: str) -> ProductSuggestion | None:
    query = urlencode({"upc": barcode})
    request = Request(
        f"https://api.upcitemdb.com/prod/trial/lookup?{query}",
        headers={"Accept": "application/json"},
    )
    try:
        with urlopen(request, timeout=2) as response:
            data = json.loads(response.read(256_000))
    except URLError, OSError, ValueError:
        return None
    if not isinstance(data, dict) or data.get("code") != "OK":
        return None
    items = data.get("items")
    if not isinstance(items, list):
        return None
    matches = set()
    for item in items:
        if not isinstance(item, dict):
            continue
        title = item.get("title")
        if not isinstance(title, str) or not title.strip():
            continue
        for code in (item.get("ean"), item.get("upc"), item.get("gtin")):
            if not isinstance(code, str):
                continue
            try:
                exact = parse_barcode(code)[1] == lookup_value
            except ValueError:
                continue
            if exact:
                brand = item.get("brand")
                label = (brand.strip()[:200] or None) if isinstance(brand, str) else None
                matches.add((title.strip()[:200], label))
                break
    if len(matches) != 1:
        return None
    name, brand = matches.pop()
    return ProductSuggestion(
        name=name,
        brand=brand,
        source_name="UPCitemdb",
        source_url=HttpUrl(f"https://www.upcitemdb.com/upc/{barcode}"),
    )
