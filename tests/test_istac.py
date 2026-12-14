import json
from pathlib import Path

import httpx
import pytest

from bullwhip_bench.cli import EXIT_FAILURE, EXIT_OK, main
from bullwhip_bench.demand import read_monthly_series
from bullwhip_bench.istac import IstacError, fetch_monthly_tourists, parse_indicator_data

FIXTURE = Path(__file__).parent / "fixtures" / "istac_turistas_es704.json"


def fixture_payload() -> object:
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def mock_client(status: int = 200) -> httpx.Client:
    def respond(request: httpx.Request) -> httpx.Response:
        assert "GEOGRAPHICAL[ES704]" in request.url.params["representation"]
        return httpx.Response(status, json=fixture_payload())

    return httpx.Client(transport=httpx.MockTransport(respond))


def test_parse_reads_values_in_format_order() -> None:
    series = parse_indicator_data(fixture_payload(), "ES704")

    assert series["2023-01"] == 170697
    assert series["2025-03"] == 253059
    assert series["2025-12"] == 225686


def test_parse_skips_missing_markers() -> None:
    series = parse_indicator_data(fixture_payload(), "ES704")

    assert "2020-04" not in series
    assert "2020-06" in series


def test_parse_rejects_unknown_island() -> None:
    with pytest.raises(IstacError, match="ES999"):
        parse_indicator_data(fixture_payload(), "ES999")


def test_parse_rejects_malformed_payload() -> None:
    with pytest.raises(IstacError, match="unexpected"):
        parse_indicator_data({"format": ["TIME"]}, "ES704")


def test_fetch_filters_years() -> None:
    with mock_client() as client:
        series = fetch_monthly_tourists(client, "Fuerteventura", 2024, 2024)

    assert list(series) == [f"2024-{month:02d}" for month in range(1, 13)]


def test_fetch_refuses_uncovered_island() -> None:
    with mock_client() as client, pytest.raises(IstacError, match="El Hierro"):
        fetch_monthly_tourists(client, "El Hierro", 2024, 2024)


def test_fetch_reports_http_errors() -> None:
    with mock_client(status=503) as client, pytest.raises(IstacError, match="request failed"):
        fetch_monthly_tourists(client, "Fuerteventura", 2024, 2024)


def test_cli_reproduces_committed_series(tmp_path: Path) -> None:
    output = tmp_path / "series.csv"
    exit_code = main(["fetch-tourism", "--output", str(output)], make_client=mock_client)

    committed = Path(__file__).parent.parent / "data" / "istac_turistas_fuerteventura.csv"
    assert exit_code == EXIT_OK
    assert output.read_text(encoding="utf-8") == committed.read_text(encoding="utf-8")
    assert len(read_monthly_series(output)) == 36


def test_cli_exits_with_failure_on_http_error(tmp_path: Path) -> None:
    exit_code = main(
        ["fetch-tourism", "--output", str(tmp_path / "x.csv")],
        make_client=lambda: mock_client(status=500),
    )

    assert exit_code == EXIT_FAILURE
