"""Command-line entry point ``bullwhip-bench``."""

import argparse
import logging
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path

from bullwhip_bench.config import ConfigError, load_config
from bullwhip_bench.run_record import collect_metadata, write_run_record

logger = logging.getLogger(__name__)

PACKAGE_DIR = Path(__file__).resolve().parent
EXIT_OK = 0
EXIT_USAGE = 2


def build_parser() -> argparse.ArgumentParser:
    """Argument parser for every subcommand."""
    parser = argparse.ArgumentParser(
        prog="bullwhip-bench",
        description="Bullwhip effect in a doubly insular Canary Islands supply chain.",
    )
    subcommands = parser.add_subparsers(dest="command", required=True)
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
    return parser


def run_smoke(config_path: Path, output_dir: Path | None) -> Path:
    """Load the config, apply the output override and write the run record."""
    config = load_config(config_path)
    if output_dir is not None:
        config = config.model_copy(update={"output_dir": output_dir})
    run_metadata = collect_metadata(config, now=datetime.now(UTC), repo_dir=PACKAGE_DIR)
    return write_run_record(config, run_metadata)


def main(argv: Sequence[str] | None = None) -> int:
    """Parse arguments, dispatch the subcommand and return the process exit code."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    args = build_parser().parse_args(argv)
    try:
        run_dir = run_smoke(args.config, args.output_dir)
    except ConfigError as error:
        logger.error("%s", error)
        return EXIT_USAGE
    logger.info("run record written to %s", run_dir)
    return EXIT_OK
