"""Conservative parsing of free-text job locations."""

import pytest

from job_hunter.collectors.location_text import ParsedLocation, parse_location_text


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Remote - Brazil", ParsedLocation(country_code="BR", state_code=None, city=None)),
        ("Brasil (Remoto)", ParsedLocation(country_code="BR", state_code=None, city=None)),
        ("Remoto Brasil", ParsedLocation(country_code="BR", state_code=None, city=None)),
        ("Remota no Brasil", ParsedLocation(country_code="BR", state_code=None, city=None)),
        ("Remote within Brazil", ParsedLocation(country_code="BR", state_code=None, city=None)),
        (
            "Florianópolis, SC",
            ParsedLocation(country_code=None, state_code="SC", city="Florianópolis"),
        ),
        (
            "São Paulo, SP, Brazil",
            ParsedLocation(country_code="BR", state_code="SP", city="São Paulo"),
        ),
        ("São Paulo, Brazil", ParsedLocation(country_code="BR", state_code="SP", city="São Paulo")),
        ("Santa Catarina, Brazil", ParsedLocation(country_code="BR", state_code="SC", city=None)),
        (
            "Hybrid - Rio de Janeiro",
            ParsedLocation(country_code=None, state_code="RJ", city="Rio de Janeiro"),
        ),
        (
            "Belo Horizonte / Remote",
            ParsedLocation(country_code=None, state_code=None, city="Belo Horizonte"),
        ),
        (
            "Charleston, SC, United States",
            ParsedLocation(country_code="US", state_code="SC", city="Charleston"),
        ),
        ("Remote - LATAM", ParsedLocation(country_code=None, state_code=None, city=None)),
        ("Remote LATAM", ParsedLocation(country_code=None, state_code=None, city=None)),
        ("Remote outside Brazil", ParsedLocation(country_code=None, state_code=None, city=None)),
        (
            "Cidade Exemplo",
            ParsedLocation(country_code=None, state_code=None, city="Cidade Exemplo"),
        ),
        ("", ParsedLocation(country_code=None, state_code=None, city=None)),
    ],
)
def test_parse_location_text(raw: str, expected: ParsedLocation) -> None:
    assert parse_location_text(raw) == expected
