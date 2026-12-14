"""Compare analysed runs that differ only in the fixed order cost.

Each run directory must hold the ``config.yaml`` written by ``run`` and the
tables written by ``analyse``. Only the headline scenario (seasonal demand,
base reliability) enters the comparison; tunable policies were retuned in
each run, so every row compares policies at their own best parameters.
"""

from collections.abc import Sequence
from pathlib import Path

import pandas as pd

from bullwhip_bench.analysis import (
    BASELINE_POLICY,
    COST_METRIC,
    HEADLINE_DEMAND,
    HEADLINE_RELIABILITY,
    INVENTORY_COST_METRIC,
    PRIMARY_METRIC,
)
from bullwhip_bench.config import RunConfig, load_config
from bullwhip_bench.run_record import RESOLVED_CONFIG_FILENAME

SWEEP_METRICS = (PRIMARY_METRIC, INVENTORY_COST_METRIC, COST_METRIC)
SIGNIFICANCE_LEVEL = 0.05
COMPARISON_COLUMNS = [
    "metric",
    "n_pairs",
    "mean_first",
    "mean_second",
    "median_difference",
    "ci_low",
    "ci_high",
    "p_value",
    "rank_biserial",
]


class SweepError(ValueError):
    """Raised when the runs cannot be compared as an order-cost sweep."""


def fixed_order_cost(config: RunConfig) -> float:
    """The fixed order cost shared by every stage of a run.

    Raises
    ------
    SweepError
        If the stages have different fixed order costs.
    """
    costs = config.costs
    values = {costs.retailer.fixed_order, costs.distributor.fixed_order, costs.hub.fixed_order}
    if len(values) != 1:
        raise SweepError(f"run {config.name} has stage-specific fixed order costs {values}")
    return values.pop()


def _read_headline(run_dir: Path, table: str, cost: float) -> pd.DataFrame:
    path = run_dir / f"{table}.csv"
    if not path.is_file():
        raise SweepError(f"{path} not found; run analyse on {run_dir} first")
    frame = pd.read_csv(path)
    focus = (frame["demand"] == HEADLINE_DEMAND) & (
        frame["reliability_scale"] == HEADLINE_RELIABILITY
    )
    return frame[focus].assign(fixed_order_cost=cost)


def chain_contrasts(frames: Sequence[pd.DataFrame]) -> pd.DataFrame:
    """Chain contrasts for stockout days and cost, with direction and 5 % significance."""
    table = pd.concat(frames, ignore_index=True)
    table = table[table["metric"].isin(SWEEP_METRICS)]
    return _flagged(table[["fixed_order_cost", "policy", "contrast", *COMPARISON_COLUMNS]])


def policy_contrasts(frames: Sequence[pd.DataFrame]) -> pd.DataFrame:
    """Each policy minus tuned periodic base-stock, per chain, with direction and significance."""
    table = pd.concat(frames, ignore_index=True)
    table = table[table["metric"].isin(SWEEP_METRICS)]
    return _flagged(table[["fixed_order_cost", "chain", "policy", *COMPARISON_COLUMNS]])


def _flagged(table: pd.DataFrame) -> pd.DataFrame:
    sign = table["median_difference"].gt(0).astype(int) - table["median_difference"].lt(0)
    return table.assign(
        direction=sign.map({1: "higher", 0: "equal", -1: "lower"}),
        significant=table["p_value"] < SIGNIFICANCE_LEVEL,
    ).reset_index(drop=True)


def policy_ranking(frames: Sequence[pd.DataFrame]) -> pd.DataFrame:
    """Policies ranked by mean cost within each run and chain, 1 = cheapest.

    Also reports the share of mean cost that is fixed order fees.
    """
    table = pd.concat(frames, ignore_index=True)
    table = table.assign(
        cost_rank=table.groupby(["fixed_order_cost", "chain"])["total_cost_mean"]
        .rank(method="min")
        .astype(int),
        order_fee_share=table["order_fees_mean"] / table["total_cost_mean"],
    )
    columns = [
        "fixed_order_cost",
        "chain",
        "policy",
        "cost_rank",
        "total_cost_mean",
        "order_fee_share",
        "retailer_stockout_days_mean",
    ]
    return table[columns].sort_values(
        ["fixed_order_cost", "chain", "cost_rank"], ignore_index=True
    )


def sweep_tables(run_dirs: Sequence[Path]) -> dict[str, pd.DataFrame]:
    """Chain contrasts, policy contrasts and cost ranking across the runs.

    Raises
    ------
    SweepError
        If fewer than two runs are given, two runs share a fixed order cost, or
        a run lacks its config or analysis tables.
    """
    if len(run_dirs) < 2:  # noqa: PLR2004
        raise SweepError("an order-cost sweep needs at least two run directories")
    costs = [fixed_order_cost(load_config(path / RESOLVED_CONFIG_FILENAME)) for path in run_dirs]
    if len(set(costs)) != len(costs):
        raise SweepError(f"runs must differ in fixed order cost, got {costs}")
    pairs = list(zip(run_dirs, costs, strict=True))
    return {
        "chain_contrasts": chain_contrasts(
            [_read_headline(path, "chain_comparison", cost) for path, cost in pairs]
        ),
        "policy_contrasts": policy_contrasts(
            [_read_headline(path, "policy_comparison", cost) for path, cost in pairs]
        ),
        "policy_ranking": policy_ranking(
            [_read_headline(path, "summary", cost) for path, cost in pairs]
        ),
    }


def sweep_report(tables: dict[str, pd.DataFrame]) -> str:
    """Markdown summary: decomposition per cost, baseline comparisons and cost ranks."""
    chains = tables["chain_contrasts"]
    ranking = tables["policy_ranking"]
    policies = tables["policy_contrasts"]
    sections = [
        "## Chain contrasts\n\n" + _markdown(_compact(chains, ["policy", "contrast", "metric"])),
        "## Policy minus tuned periodic base-stock\n\n"
        + _markdown(_compact(policies, ["chain", "policy", "metric"])),
        "## Cost ranking (1 = cheapest)\n\n" + _markdown(_ranks(ranking)),
        "## Fixed order fees as a share of tuned periodic base-stock's cost\n\n"
        + _markdown(_fee_shares(ranking)),
    ]
    return "\n".join(sections)


def _compact(table: pd.DataFrame, keys: list[str]) -> pd.DataFrame:
    cell = (
        table["median_difference"].map("{:,.1f}".format)
        + " (p="
        + table["p_value"].map("{:.2g}".format)
        + ", r="
        + table["rank_biserial"].map("{:.2f}".format)
        + ")"
    )
    wide = table.assign(cell=cell).pivot_table(
        index=keys, columns="fixed_order_cost", values="cell", aggfunc="first"
    )
    return _cost_columns(wide)


def _ranks(ranking: pd.DataFrame) -> pd.DataFrame:
    wide = ranking.pivot_table(
        index=["chain", "policy"], columns="fixed_order_cost", values="cost_rank"
    )
    return _cost_columns(wide.astype(int))


def _fee_shares(ranking: pd.DataFrame) -> pd.DataFrame:
    baseline = ranking[ranking["policy"] == BASELINE_POLICY]
    wide = baseline.pivot_table(
        index="chain", columns="fixed_order_cost", values="order_fee_share"
    )
    return _cost_columns(wide.map("{:.0%}".format))


def _cost_columns(wide: pd.DataFrame) -> pd.DataFrame:
    wide.columns = [f"K = {cost:g}" for cost in wide.columns]
    return wide.reset_index()


def _markdown(table: pd.DataFrame) -> str:
    header = "| " + " | ".join(str(column) for column in table.columns) + " |"
    rule = "|" + "---|" * len(table.columns)
    rows = ["| " + " | ".join(str(value) for value in row) + " |" for row in table.to_numpy()]
    return "\n".join([header, rule, *rows]) + "\n"


def write_sweep(run_dirs: Sequence[Path], output_dir: Path) -> list[Path]:
    """Write the three sweep tables as CSV and ``order_cost_sensitivity.md``."""
    tables = sweep_tables(run_dirs)
    output_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for name, table in tables.items():
        written.append(output_dir / f"{name}.csv")
        table.to_csv(written[-1], index=False)
    written.append(output_dir / "order_cost_sensitivity.md")
    written[-1].write_text(sweep_report(tables), encoding="utf-8")
    return written
