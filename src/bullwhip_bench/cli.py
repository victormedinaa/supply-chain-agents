"""Command-line entry point ``bullwhip-bench``."""

import argparse
import logging
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from pathlib import Path

import httpx

from bullwhip_bench.config import ConfigError, load_config
from bullwhip_bench.istac import (
    ATTRIBUTION,
    ISLAND_CODES,
    IstacError,
    fetch_monthly_tourists,
    write_monthly_series,
)
from bullwhip_bench.run_record import collect_metadata, write_run_record

logger = logging.getLogger(__name__)

PACKAGE_DIR = Path(__file__).resolve().parent
EXIT_OK = 0
EXIT_FAILURE = 1
EXIT_USAGE = 2
HTTP_TIMEOUT_SECONDS = 30.0

ClientFactory = Callable[[], httpx.Client]


def build_parser() -> argparse.ArgumentParser:
    """Argument parser for every subcommand."""
    parser = argparse.ArgumentParser(
        prog="bullwhip-bench",
        description="Bullwhip effect in a doubly insular Canary Islands supply chain.",
    )
    subcommands = parser.add_subparsers(dest="command", required=True)
    _add_smoke(subcommands)
    _add_fetch_tourism(subcommands)
    return parser


def _add_smoke(subcommands: "argparse._SubParsersAction[argparse.ArgumentParser]") -> None:
    smoke = subcommands.add_parser(
        "smoke",
        help="validate a config and write its run record",
        description=(
            "Validate a YAML run config, then write the resolved config (config.yaml) "
            "and provenance (run.json: git SHA, seed, package versions) to "
            "OUTPUT_DIR/NAME."
        ),
    )
    smoke.add_argument(
        "--config",
        type=Path,
        required=True,
        help="path to a YAML run config, for example configs/smoke.yaml",
    )
    smoke.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="override the output_dir field of the config",
    )


def _add_fetch_tourism(subcommands: "argparse._SubParsersAction[argparse.ArgumentParser]") -> None:
    fetch = subcommands.add_parser(
        "fetch-tourism",
        help="download monthly tourist arrivals of one island from ISTAC",
        description=(
            "Download the ISTAC indicator TURISTAS (monthly tourists received) for one "
            f"island and write it as a month,tourists CSV. {ATTRIBUTION}."
        ),
    )
    fetch.add_argument(
        "--island",
        choices=sorted(ISLAND_CODES),
        default="Fuerteventura",
        help="island to download (default: Fuerteventura)",
    )
    fetch.add_argument("--first-year", type=int, default=2023, help="first year (default: 2023)")
    fetch.add_argument("--last-year", type=int, default=2025, help="last year (default: 2025)")
    fetch.add_argument(
        "--output",
        type=Path,
        default=Path("data/istac_turistas_fuerteventura.csv"),
        help="CSV to write (default: data/istac_turistas_fuerteventura.csv)",
    )


def run_smoke(config_path: Path, output_dir: Path | None) -> Path:
    """Load the config, apply the output override and write the run record."""
    config = load_config(config_path)
    if output_dir is not None:
        config = config.model_copy(update={"output_dir": output_dir})
    run_metadata = collect_metadata(config, now=datetime.now(UTC), repo_dir=PACKAGE_DIR)
    return write_run_record(config, run_metadata)


def run_fetch_tourism(args: argparse.Namespace, make_client: ClientFactory) -> Path:
    """Download the requested series and write it to ``args.output``."""
    with make_client() as client:
        series = fetch_monthly_tourists(client, args.island, args.first_year, args.last_year)
    write_monthly_series(series, args.output)
    return Path(args.output)


def _default_client() -> httpx.Client:
    return httpx.Client(timeout=HTTP_TIMEOUT_SECONDS)


def main(argv: Sequence[str] | None = None, make_client: ClientFactory = _default_client) -> int:
    """Parse arguments, dispatch the subcommand and return the process exit code.

    ``make_client`` builds the HTTP client for commands that download data;
    tests inject one backed by ``httpx.MockTransport``.
    """
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    args = build_parser().parse_args(argv)
    try:
        if args.command == "fetch-tourism":
            written = run_fetch_tourism(args, make_client)
            logger.info("wrote %s (%s)", written, ATTRIBUTION)
        else:
            written = run_smoke(args.config, args.output_dir)
            logger.info("run record written to %s", written)
    except ConfigError as error:
        logger.error("%s", error)
        return EXIT_USAGE
    except IstacError as error:
        logger.error("%s", error)
        return EXIT_FAILURE
    return EXIT_OK
