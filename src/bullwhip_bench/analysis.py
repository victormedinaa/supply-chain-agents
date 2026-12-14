"""Summaries and paired comparisons of an experiment's ``episodes.csv``.

Pre-registered primary comparison: retailer stockout days in the
double-insular chain minus the control chain, on identical seeds, per policy,
under seasonal demand and the base reliability scale. Every other comparison
is secondary.
"""

from collections.abc import Iterator
from dataclasses import asdict
from pathlib import Path

import numpy as np
import pandas as pd

from bullwhip_bench.config import ChainKind, DemandKind
from bullwhip_bench.statistics import paired_comparison

PRIMARY_METRIC = "retailer_stockout_days"
CHAIN_METRICS = ("retailer_stockout_days", "fill_rate", "bullwhip_retailer", "bullwhip_hub")
POLICY_METRICS = ("total_cost", "retailer_stockout_days")
SUMMARY_METRICS = (
    "total_cost",
    "fill_rate",
    "retailer_stockout_days",
    "bullwhip_retailer",
    "bullwhip_distributor",
    "bullwhip_hub",
    "fallbacks",
    "mean_latency_seconds",
)
BASELINE_POLICY = "base_stock"
HEADLINE_DEMAND = DemandKind.SEASONAL.value
HEADLINE_RELIABILITY = 1.0
MIN_PAIRS = 2
CELL = ["chain", "demand", "reliability_scale", "policy"]
SCENARIO = ["demand", "reliability_scale"]


def summarise(episodes: pd.DataFrame) -> pd.DataFrame:
    """Mean, standard deviation and count of each metric per cell and policy."""
    present = [metric for metric in SUMMARY_METRICS if metric in episodes]
    grouped = episodes.groupby(CELL)[present]
    parts = [grouped.agg(stat).add_suffix(f"_{stat}") for stat in ("mean", "std", "count")]
    return pd.concat(parts, axis=1).reset_index()


def _paired(
    first: pd.DataFrame, second: pd.DataFrame, metric: str, rng: np.random.Generator
) -> dict[str, object] | None:
    joined = first.merge(second, on="seed_index", suffixes=("_first", "_second"))
    if len(joined) < MIN_PAIRS:
        return None
    result = paired_comparison(
        joined[f"{metric}_first"].to_numpy(dtype=np.float64),
        joined[f"{metric}_second"].to_numpy(dtype=np.float64),
        rng,
    )
    return {"metric": metric, **asdict(result)}


def chain_comparisons(episodes: pd.DataFrame, rng: np.random.Generator) -> pd.DataFrame:
    """Double-insular minus control, paired by seed, per demand, reliability and policy."""
    rows = []
    for (demand, scale, policy), group in episodes.groupby(
        ["demand", "reliability_scale", "policy"]
    ):
        double = group[group["chain"] == ChainKind.DOUBLE_INSULAR.value]
        control = group[group["chain"] == ChainKind.CONTROL.value]
        for metric in CHAIN_METRICS:
            columns = ["seed_index", metric]
            row = _paired(double[columns], control[columns], metric, rng)
            if row is not None:
                rows.append(
                    {"demand": demand, "reliability_scale": scale, "policy": policy, **row}
                )
    return pd.DataFrame(rows)


def policy_comparisons(episodes: pd.DataFrame, rng: np.random.Generator) -> pd.DataFrame:
    """Each policy minus tuned base-stock, paired by seed, within each cell."""
    rows = []
    for (chain, demand, scale), group in episodes.groupby(
        ["chain", "demand", "reliability_scale"]
    ):
        baseline = group[group["policy"] == BASELINE_POLICY]
        for policy, candidate in _other_policies(group):
            for metric in POLICY_METRICS:
                columns = ["seed_index", metric]
                row = _paired(candidate[columns], baseline[columns], metric, rng)
                if row is not None:
                    labels = {"chain": chain, "demand": demand, "reliability_scale": scale}
                    rows.append({**labels, "policy": policy, **row})
    return pd.DataFrame(rows)


def _other_policies(group: pd.DataFrame) -> Iterator[tuple[str, pd.DataFrame]]:
    for policy, candidate in group.groupby("policy"):
        if policy != BASELINE_POLICY:
            yield str(policy), candidate


def headline_table(summary: pd.DataFrame, chains: pd.DataFrame) -> str:
    """Markdown table of the primary comparison and hub bullwhip, one row per policy."""
    focus = (summary["demand"] == HEADLINE_DEMAND) & (
        summary["reliability_scale"] == HEADLINE_RELIABILITY
    )
    cells = summary[focus].set_index(["policy", "chain"])
    primary = chains[
        (chains["demand"] == HEADLINE_DEMAND)
        & (chains["reliability_scale"] == HEADLINE_RELIABILITY)
        & (chains["metric"] == PRIMARY_METRIC)
    ].set_index("policy")
    lines = [
        "| Policy | n | Retailer stockout days, double | Control | Median difference [95 % CI] "
        "| Wilcoxon p | Rank-biserial r | Hub bullwhip, double | Control |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for policy in primary.index:
        lines.append(_headline_row(policy, cells, primary.loc[policy]))
    return "\n".join(lines) + "\n"


def _headline_row(policy: str, cells: pd.DataFrame, primary: pd.Series) -> str:
    double = _cell(cells, policy, ChainKind.DOUBLE_INSULAR)
    control = _cell(cells, policy, ChainKind.CONTROL)
    interval = f"[{primary['ci_low']:.1f}, {primary['ci_high']:.1f}]"
    return (
        f"| {policy} | {int(primary['n_pairs'])} "
        f"| {_mean_sd(double, PRIMARY_METRIC)} | {_mean_sd(control, PRIMARY_METRIC)} "
        f"| {primary['median_difference']:.1f} {interval} "
        f"| {primary['p_value']:.2g} | {primary['rank_biserial']:.2f} "
        f"| {_mean_sd(double, 'bullwhip_hub')} | {_mean_sd(control, 'bullwhip_hub')} |"
    )


def _cell(cells: pd.DataFrame, policy: str, chain: ChainKind) -> pd.Series:
    row = cells.xs((policy, chain.value))
    if not isinstance(row, pd.Series):
        raise TypeError(f"expected one summary row for {policy} in {chain.value}")
    return row


def _mean_sd(row: pd.Series, metric: str) -> str:
    return f"{row[f'{metric}_mean']:.1f} ± {row[f'{metric}_std']:.1f}"


def analyse(run_dir: Path, rng: np.random.Generator) -> dict[str, pd.DataFrame]:
    """Write summary.csv, chain_comparison.csv, policy_comparison.csv and headline.md."""
    episodes = pd.read_csv(run_dir / "episodes.csv")
    tables = {
        "summary": summarise(episodes),
        "chain_comparison": chain_comparisons(episodes, rng),
        "policy_comparison": policy_comparisons(episodes, rng),
    }
    for name, table in tables.items():
        table.to_csv(run_dir / f"{name}.csv", index=False)
    if not tables["chain_comparison"].empty:
        headline = headline_table(tables["summary"], tables["chain_comparison"])
        (run_dir / "headline.md").write_text(headline, encoding="utf-8")
    return tables
