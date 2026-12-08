import json
from io import BytesIO

import pytest

from argent.domain.catalogue import parse_barcode
from argent.integrations import barcode_reference

UPC = "019498182624"


@pytest.mark.parametrize("case", ["match", "wrong code", "ambiguous", "offline"])
def test_public_lookup_requires_a_unique_exact_barcode(monkeypatch, case: str) -> None:
    item = {"upc": UPC, "title": "Test product", "brand": "Test brand"}
    items = [item]
    if case == "wrong code":
        item["upc"] = "019498182631"
    elif case == "ambiguous":
        items.append({"ean": "0019498182624", "title": "Different product"})

    def open_response(request, *, timeout):
        assert request.full_url.endswith(f"?upc={UPC}")
        assert timeout == 2
        if case == "offline":
            raise TimeoutError
        return BytesIO(json.dumps({"code": "OK", "items": items}).encode())

    monkeypatch.setattr(barcode_reference, "urlopen", open_response)
    suggestion = barcode_reference.lookup_upcitemdb(UPC, parse_barcode(UPC)[1])
    if case == "match":
        assert suggestion
        assert suggestion.name == "Test product"
        assert suggestion.film is None
    else:
        assert suggestion is None
