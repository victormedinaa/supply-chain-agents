"""Monthly tourist arrivals by island from the ISTAC indicators API.

Source: Instituto Canario de Estadística (ISTAC), indicator ``TURISTAS``
("Turistas recibidos"), ``https://datos.canarias.es/api/estadisticas/indicators/v1.0``.
The API needs no key. Observations come as one flat list in row-major order of
the dimensions named in the response's ``format`` field.
"""

import csv
from collections.abc import Mapping
from pathlib import Path

import httpx
from pydantic import BaseModel, ValidationError

API_BASE = "https://datos.canarias.es/api/estadisticas/indicators/v1.0"
INDICATOR = "TURISTAS"
ATTRIBUTION = "Fuente: Instituto Canario de Estadística (ISTAC)"
MISSING_MARKER = "."
ISLAND_CODES = {
    "Fuerteventura": "ES704",
    "Gran Canaria": "ES705",
    "La Palma": "ES707",
    "Lanzarote": "ES708",
    "Tenerife": "ES709",
}


class IstacError(RuntimeError):
    """Raised when the ISTAC API answers with an error or an unexpected payload."""


def data_url(island_code: str) -> str:
    """URL of the monthly absolute series of one island."""
    representation = f"GEOGRAPHICAL[{island_code}],MEASURE[ABSOLUTE]"
    return (
        f"{API_BASE}/indicators/{INDICATOR}/data"
        f"?representation={representation}&granularity=TIME[MONTHLY]"
    )


def fetch_monthly_tourists(
    client: httpx.Client, island: str, first_year: int, last_year: int
) -> dict[str, float]:
    """Monthly tourists of ``island`` for the inclusive year range, keyed ``YYYY-MM``.

    Raises
    ------
    IstacError
        If the island is not covered by the indicator, the request fails, or
        the payload is malformed.
    """
    if island not in ISLAND_CODES:
        covered = ", ".join(sorted(ISLAND_CODES))
        raise IstacError(f"ISTAC {INDICATOR} has no series for {island}; covered: {covered}")
    code = ISLAND_CODES[island]
    try:
        response = client.get(data_url(code))
        response.raise_for_status()
    except httpx.HTTPError as error:
        raise IstacError(f"ISTAC request failed: {error}") from error
    series = parse_indicator_data(response.json(), code)
    return {
        month: value
        for month, value in series.items()
        if first_year <= int(month[:4]) <= last_year
    }


class _Representation(BaseModel):
    index: dict[str, int]


class _Dimension(BaseModel):
    representation: _Representation


class IndicatorData(BaseModel):
    """The parts of an indicator ``/data`` response this module reads."""

    format: list[str]
    dimension: dict[str, _Dimension]
    observation: list[str | None]


def parse_indicator_data(payload: object, island_code: str) -> dict[str, float]:
    """Extract the monthly series of one island from an indicator data payload.

    Missing observations (``null`` or ``"."``) are skipped.

    Raises
    ------
    IstacError
        If the payload does not validate or lacks the island.
    """
    try:
        data = IndicatorData.model_validate(payload)
        indices = {name: data.dimension[name].representation.index for name in data.format}
        geography, time = indices["GEOGRAPHICAL"], indices["TIME"]
    except (ValidationError, KeyError) as error:
        raise IstacError(f"unexpected ISTAC payload: {error}") from error
    if island_code not in geography:
        raise IstacError(f"island {island_code} not in the ISTAC payload")
    sizes = [len(indices[name]) for name in data.format]
    fixed = {"GEOGRAPHICAL": geography[island_code], "MEASURE": 0}
    series: dict[str, float] = {}
    for month, time_position in time.items():
        position = {**fixed, "TIME": time_position}
        value = data.observation[_flat_index([position[name] for name in data.format], sizes)]
        if value is not None and value != MISSING_MARKER:
            series[month] = float(value)
    return dict(sorted(series.items()))


def _flat_index(positions: list[int], sizes: list[int]) -> int:
    flat = 0
    for position, size in zip(positions, sizes, strict=True):
        flat = flat * size + position
    return flat


def write_monthly_series(series: Mapping[str, float], path: Path) -> None:
    """Write a ``month,tourists`` CSV, the format :mod:`bullwhip_bench.demand` reads."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(["month", "tourists"])
        for month, value in sorted(series.items()):
            writer.writerow([month, f"{value:.0f}"])
