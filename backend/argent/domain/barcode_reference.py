from pydantic import BaseModel, Field, HttpUrl

from argent.domain.catalogue import FilmFormat, FilmType


class FilmReference(BaseModel):
    manufacturer_name: str
    manufacturer_aliases: tuple[str, ...] = Field(default=(), exclude=True)
    manufacturer_slug: str
    manufacturer_website: HttpUrl
    commercial_name: str
    nominal_iso: int
    film_type: FilmType
    nominal_process: str
    technical_documentation_url: HttpUrl
    format: FilmFormat
    exposure_count: int | None = None
    package_count: int
    manufacturer_sku: str


class ProductSuggestion(BaseModel):
    name: str
    brand: str | None = None
    source_name: str
    source_url: HttpUrl
    film: FilmReference | None = None
