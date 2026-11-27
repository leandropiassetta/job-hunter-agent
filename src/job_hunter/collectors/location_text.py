"""Conservative parsing of free-text job locations shared by public connectors."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from types import MappingProxyType

_SEGMENT_SEPARATOR = re.compile(r"[,;/|()]|\s[-–—]\s")
_REMOTE_SCOPE = re.compile(r"(?:remote(?: (?:from|in|within))?|remot[oa](?: (?:no|na|em))?) (.+)")

COUNTRY_CODES = MappingProxyType(
    {
        "brazil": "BR",
        "brasil": "BR",
        "br": "BR",
        "united states": "US",
        "usa": "US",
        "us": "US",
        "portugal": "PT",
        "argentina": "AR",
        "mexico": "MX",
        "colombia": "CO",
        "chile": "CL",
        "uruguay": "UY",
        "canada": "CA",
    }
)

IGNORED_SEGMENTS = frozenset(
    {
        "remote",
        "remoto",
        "remota",
        "home office",
        "hybrid",
        "hibrido",
        "hibrida",
        "onsite",
        "on-site",
        "presencial",
        "anywhere",
        "latam",
        "latin america",
        "america latina",
        "americas",
        "worldwide",
        "global",
        "emea",
        "europe",
        "north america",
    }
)

STATE_CODES_BY_NAME = MappingProxyType(
    {
        "acre": "AC",
        "alagoas": "AL",
        "amapa": "AP",
        "amazonas": "AM",
        "bahia": "BA",
        "ceara": "CE",
        "distrito federal": "DF",
        "espirito santo": "ES",
        "goias": "GO",
        "maranhao": "MA",
        "mato grosso": "MT",
        "mato grosso do sul": "MS",
        "minas gerais": "MG",
        "para": "PA",
        "paraiba": "PB",
        "parana": "PR",
        "pernambuco": "PE",
        "piaui": "PI",
        "rio de janeiro": "RJ",
        "rio grande do norte": "RN",
        "rio grande do sul": "RS",
        "rondonia": "RO",
        "roraima": "RR",
        "santa catarina": "SC",
        "sao paulo": "SP",
        "sergipe": "SE",
        "tocantins": "TO",
    }
)

# State names that are also the name of their capital city.
_STATE_NAMES_THAT_ARE_CITIES = frozenset({"sao paulo", "rio de janeiro"})


@dataclass(frozen=True, slots=True)
class ParsedLocation:
    country_code: str | None
    state_code: str | None
    city: str | None


def _fold(value: str) -> str:
    decomposed = unicodedata.normalize("NFKD", value)
    without_accents = "".join(
        character for character in decomposed if not unicodedata.combining(character)
    )
    return " ".join(without_accents.casefold().split())


def parse_location_text(value: str) -> ParsedLocation:
    """Extract only what the text states; anything else stays None."""
    country_code: str | None = None
    state_code: str | None = None
    city: str | None = None
    for raw_segment in _SEGMENT_SEPARATOR.split(value):
        segment = raw_segment.strip()
        if not segment:
            continue
        folded = _fold(segment)
        if folded in COUNTRY_CODES:
            country_code = country_code or COUNTRY_CODES[folded]
        elif folded in IGNORED_SEGMENTS:
            continue
        elif remote_scope := _REMOTE_SCOPE.fullmatch(folded):
            country_code = country_code or COUNTRY_CODES.get(remote_scope[1])
        elif len(segment) == 2 and segment.isalpha():
            state_code = state_code or segment.upper()
        elif folded in STATE_CODES_BY_NAME:
            state_code = state_code or STATE_CODES_BY_NAME[folded]
            if folded in _STATE_NAMES_THAT_ARE_CITIES:
                city = city or segment
        else:
            city = city or segment
    return ParsedLocation(country_code=country_code, state_code=state_code, city=city)
