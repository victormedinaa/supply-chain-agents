"""Command-line entry point ``bullwhip-bench``."""

import argparse
import logging
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import httpx
import numpy as np
import pandas as pd

from bullwhip_bench.analysis import analyse
from bullwhip_bench.composition import build_chat
from bullwhip_bench.config import ConfigError, RunConfig, load_config
from bullwhip_bench.experiment import (
    EPISODES_FILENAME,
    LLM_POLICIES,
    TRAJECTORIES_FILENAME,
    run_experiment,
    write_tables,
)
from bullwhip_bench.figures import write_figures
from bullwhip_bench.istac import (
    ATTRIBUTION,
    ISLAND_CODES,
    IstacError,
    fetch_monthly_tourists,
    write_monthly_series,
)
from bullwhip_bench.llm.chat import ChatError
from bullwhip_bench.llm.replay import CacheMissError
from bullwhip_bench.policies.registry import REGISTRY, UnknownPolicyError, resolve_policy
from bullwhip_bench.run_record import (
    RESOLVED_CONFIG_FILENAME,
    collect_metadata,
    write_run_record,
)
from bullwhip_bench.sensitivity import SweepError, write_sweep

logger = logging.getLogger(__name__)

PACKAGE_DIR = Path(__file__).resolve().parent
EXIT_OK = 0
EXIT_FAILURE = 1
EXIT_USAGE = 2
HTTP_TIMEOUT_SECONDS = 30.0

ClientFactory = Callable[[], httpx.Client]


def _add_run_options(run: argparse.ArgumentParser) -> None:
    run.add_argument(
        "--config", type=Path, required=True, help="YAML run config, e.g. configs/smoke.yaml"
    )
    run.add_argument(
        "--output-dir", type=Path, default=None, help="override the output_dir field of the config"
    )
    run.add_argument(
        "--cache-mode",
        choices=["replay", "record", "off"],
        default=None,
        help="override llm.cache_mode: replay offline, record on a miss, or bypass the cache",
    )
    run.add_argument(
        "--policies",
        default=None,
        help=(
            "comma-separated policies replacing the config's list: registered names "
            "or module:Class import paths"
        ),
    )


def _add_analyse_options(analyse: argparse.ArgumentParser) -> None:
    analyse.add_argument(
        "--run-dir", type=Path, required=True, help="directory written by run, e.g. runs/smoke"
    )
    analyse.add_argument(
        "--figures-dir",
        type=Path,
        default=None,
        help="where to write PNG figures (default: RUN_DIR/figures)",
    )
    analyse.add_argument(
        "--seed", type=int, default=0, help="seed of the bootstrap resampling (default: 0)"
    )


def _add_sweep_options(sweep: argparse.ArgumentParser) -> None:
    sweep.add_argument(
        "--run-dirs",
        type=Path,
        nargs="+",
        required=True,
        help="two or more analysed run directories, one per fixed order cost",
    )
    sweep.add_argument(
        "--output-dir",
        type=Path,
        required=True,
        help="where to write the sweep tables, e.g. results/order_cost_sensitivity",
    )


def _add_fetch_options(fetch: argparse.ArgumentParser) -> None:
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


OptionAdder = Callable[[argparse.ArgumentParser], None]


@dataclass(frozen=True)
class Subcommand:
    """Name, help texts and option adder of one subcommand."""

    name: str
    help: str
    description: str
    add_options: OptionAdder | None = None


SUBCOMMANDS = (
    Subcommand(
        "run",
        "tune and evaluate the configured grid of policies",
        "Run the experiment grid of a YAML config and write config.yaml, run.json "
        "(git SHA, seed, package versions), episodes.csv, tuning.csv and "
        "trajectories.csv.gz to OUTPUT_DIR/NAME.",
        _add_run_options,
    ),
    Subcommand(
        "analyse",
        "summarise a finished run and draw its figures",
        "Read RUN_DIR/episodes.csv and write summary.csv, chain_comparison.csv, "
        "policy_comparison.csv and headline.md to RUN_DIR, and PNG figures to FIGURES_DIR.",
        _add_analyse_options,
    ),
    Subcommand(
        "compare-order-costs",
        "compare analysed runs that differ only in the fixed order cost",
        "Read config.yaml, summary.csv, chain_comparison.csv and policy_comparison.csv "
        "of each RUN_DIR and write chain_contrasts.csv, policy_contrasts.csv, "
        "policy_ranking.csv and order_cost_sensitivity.md to OUTPUT_DIR.",
        _add_sweep_options,
    ),
    Subcommand(
        "list-policies",
        "list registered policies",
        "List registered policy names; any module:Class import path also works.",
    ),
    Subcommand(
        "fetch-tourism",
        "download monthly tourist arrivals of one island from ISTAC",
        "Download the ISTAC indicator TURISTAS (monthly tourists received) for one "
        f"island and write it as a month,tourists CSV. {ATTRIBUTION}.",
        _add_fetch_options,
    ),
)


def build_parser() -> argparse.ArgumentParser:
    """Argument parser for every subcommand in ``SUBCOMMANDS``."""
    parser = argparse.ArgumentParser(
        prog="bullwhip-bench",
        description="Bullwhip effect in a doubly insular Canary Islands supply chain.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    for command in SUBCOMMANDS:
        subparser = subparsers.add_parser(
            command.name, help=command.help, description=command.description
        )
        if command.add_options is not None:
            command.add_options(subparser)
    return parser


def resolved_config(args: argparse.Namespace) -> RunConfig:
    """Load the config and apply the command-line overrides.

    Raises
    ------
    ConfigError
        If the config is invalid or names an unknown policy.
    """
    config = load_config(args.config)
    updates: dict[str, object] = {}
    if args.output_dir is not None:
        updates["output_dir"] = args.output_dir
    if args.cache_mode is not None:
        updates["llm"] = config.llm.model_copy(update={"cache_mode": args.cache_mode})
    if args.policies is not None:
        policies = tuple(name.strip() for name in args.policies.split(",") if name.strip())
        updates["experiment"] = config.experiment.model_copy(update={"policies": policies})
    config = config.model_copy(update=updates)
    for name in config.experiment.policies:
        if name not in LLM_POLICIES:
            try:
                resolve_policy(name)
            except UnknownPolicyError as error:
                raise ConfigError(str(error)) from error
    return config


def run_grid(config: RunConfig) -> Path:
    """Run the experiment and write its tables and run record."""
    metadata = collect_metadata(config, now=datetime.now(UTC), repo_dir=PACKAGE_DIR)
    tables = run_experiment(config, build_chat(config.llm))
    run_dir = write_run_record(config, metadata)
    write_tables(tables, run_dir)
    return run_dir


def run_analysis(args: argparse.Namespace) -> list[Path]:
    """Write the analysis tables and figures of a finished run.

    Raises
    ------
    ConfigError
        If the run directory lacks its config or episodes table.
    """
    run_dir: Path = args.run_dir
    if not (run_dir / EPISODES_FILENAME).is_file():
        raise ConfigError(f"{run_dir / EPISODES_FILENAME} not found; run the experiment first")
    config = load_config(run_dir / RESOLVED_CONFIG_FILENAME)
    tables = analyse(run_dir, np.random.default_rng(args.seed))
    trajectories = pd.read_csv(run_dir / TRAJECTORIES_FILENAME)
    figures_dir = args.figures_dir or run_dir / "figures"
    return write_figures(tables, trajectories, config.simulation.warmup_days, figures_dir)


def list_policies() -> None:
    """Print one line per registered policy."""
    width = max(len(name) for name in [*REGISTRY, *LLM_POLICIES])
    for name, spec in sorted(REGISTRY.items()):
        tuned = "tuned" if spec.tunable else "fixed"
        print(f"{name:<{width}}  {tuned}  {spec.summary}")
    for name, regime in LLM_POLICIES.items():
        print(
            f"{name:<{width}}  llm    one chat-model agent per stage, {regime.value} information"
        )


def run_fetch_tourism(args: argparse.Namespace, make_client: ClientFactory) -> Path:
    """Download the requested series and write it to ``args.output``."""
    with make_client() as client:
        series = fetch_monthly_tourists(client, args.island, args.first_year, args.last_year)
    write_monthly_series(series, args.output)
    return Path(args.output)


def _default_client() -> httpx.Client:
    return httpx.Client(timeout=HTTP_TIMEOUT_SECONDS)


def _dispatch(args: argparse.Namespace, make_client: ClientFactory) -> None:
    if args.command == "list-policies":
        list_policies()
    elif args.command == "analyse":
        for path in run_analysis(args):
            logger.info("wrote %s", path)
    elif args.command == "compare-order-costs":
        for path in write_sweep(args.run_dirs, args.output_dir):
            logger.info("wrote %s", path)
    elif args.command == "fetch-tourism":
        written = run_fetch_tourism(args, make_client)
        logger.info("wrote %s (%s)", written, ATTRIBUTION)
    else:
        run_dir = run_grid(resolved_config(args))
        logger.info("results written to %s", run_dir)


def main(argv: Sequence[str] | None = None, make_client: ClientFactory = _default_client) -> int:
    """Parse arguments, dispatch the subcommand and return the process exit code.

    ``make_client`` builds the HTTP client for commands that download data;
    tests inject one backed by ``httpx.MockTransport``.
    """
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    args = build_parser().parse_args(argv)
    try:
        _dispatch(args, make_client)
    except (ConfigError, SweepError) as error:
        logger.error("%s", error)
        return EXIT_USAGE
    except (IstacError, ChatError, CacheMissError) as error:
        logger.error("%s", error)
        return EXIT_FAILURE
    return EXIT_OK
