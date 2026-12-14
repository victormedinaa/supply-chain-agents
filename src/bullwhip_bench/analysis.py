"""Summaries and paired comparisons of an experiment's ``episodes.csv``.

Pre-registered primary comparison: retailer stockout days in the
double-insular chain minus the control chain, on identical seeds, per policy,
under seasonal demand and the base reliability scale. Every other comparison
is secondary.

The stage-matched land control splits that difference in two paired
contrasts whose means add up to the total: ``extra_stage`` (land control
minus control) and ``sea_leg`` (double-insular minus land control).

Cost is compared twice: in total, and without fixed order fees
(``inventory_cost``, holding plus backorder), because a policy that orders
every day at every stage pays a fee per stage and day whatever the leg.
"""

from collections.abc import Iterator
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from bullwhip_bench.config import ChainKind, DemandKind
from bullwhip_bench.statistics import paired_comparison

PRIMARY_METRIC = "retailer_stockout_days"
COST_METRIC = "total_cost"
INVENTORY_COST_METRIC = "inventory_cost"
CHAIN_METRICS = (
    "retailer_stockout_days",
    "total_cost",
    "inventory_cost",
    "fill_rate",
    "bullwhip_retailer",
    "bullwhip_hub",
)
POLICY_METRICS = ("total_cost", "retailer_stockout_days")
SUMMARY_METRICS = (
    "total_cost",
    "order_fees",
    "inventory_cost",
    "fill_rate",
    "retailer_stockout_days",
    "bullwhip_retailer",
    "bullwhip_distributor",
    "bullwhip_hub",
    "fallbacks",
    "mean_latency_seconds",
)
BASELINE_POLICY = "periodic_base_stock"
HEADLINE_DEMAND = DemandKind.SEASONAL.value
HEADLINE_RELIABILITY = 1.0
MIN_PAIRS = 2
CELL = ["chain", "demand", "reliability_scale", "policy"]
TOTAL_CONTRAST = "total"


@dataclass(frozen=True)
class ChainContrast:
    """A paired chain difference, ``first`` minus ``second``."""

    name: str
    first: ChainKind
    second: ChainKind


CHAIN_CONTRASTS = (
    ChainContrast(TOTAL_CONTRAST, ChainKind.DOUBLE_INSULAR, ChainKind.CONTROL),
    ChainContrast("extra_stage", ChainKind.LAND_CONTROL, ChainKind.CONTROL),
    ChainContrast("sea_leg", ChainKind.DOUBLE_INSULAR, ChainKind.LAND_CONTROL),
)
DECOMPOSITION_METRICS = (
    (PRIMARY_METRIC, "stockout days", 1),
    (INVENTORY_COST_METRIC, "cost without fees", 0),
    (COST_METRIC, "total cost", 0),
)
CHAIN_ORDER = (ChainKind.DOUBLE_INSULAR, ChainKind.LAND_CONTROL, ChainKind.CONTROL)
SCENARIO = ["demand", "reliability_scale"]


def with_inventory_cost(episodes: pd.DataFrame) -> pd.DataFrame:
    """Episodes with ``inventory_cost = total_cost - order_fees`` where both are recorded."""
    if "order_fees" not in episodes:
        return episodes
    return episodes.assign(
        **{INVENTORY_COST_METRIC: episodes["total_cost"] - episodes["order_fees"]}
    )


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
    """Every chain contrast whose two chains ran, paired by seed, per scenario and policy."""
    rows = []
    metrics = [metric for metric in CHAIN_METRICS if metric in episodes]
    for (demand, scale, policy), group in episodes.groupby(
        ["demand", "reliability_scale", "policy"]
    ):
        labels = {"demand": demand, "reliability_scale": scale, "policy": policy}
        for contrast in CHAIN_CONTRASTS:
            first = group[group["chain"] == contrast.first.value]
            second = group[group["chain"] == contrast.second.value]
            for metric in metrics:
                columns = ["seed_index", metric]
                row = _paired(first[columns], second[columns], metric, rng)
                if row is not None:
                    rows.append({**labels, "contrast": contrast.name, **row})
    return pd.DataFrame(rows)


def policy_comparisons(episodes: pd.DataFrame, rng: np.random.Generator) -> pd.DataFrame:
    """Each policy minus tuned periodic base-stock, paired by seed, within each cell."""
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


def _headline_focus(frame: pd.DataFrame) -> pd.DataFrame:
    focus = (frame["demand"] == HEADLINE_DEMAND) & (
        frame["reliability_scale"] == HEADLINE_RELIABILITY
    )
    return frame[focus]


def headline_table(summary: pd.DataFrame, chains: pd.DataFrame) -> str:
    """Markdown tables of chain means and of the paired decomposition, headline scenario."""
    cells = _headline_focus(summary)
    present = [chain for chain in CHAIN_ORDER if chain.value in set(cells["chain"])]
    return (
        means_table(cells.set_index(["policy", "chain"]), present)
        + "\n"
        + decomposition_table(_headline_focus(chains))
    )


def means_table(cells: pd.DataFrame, chains: list[ChainKind]) -> str:
    """Mean ± standard deviation per policy and chain of stockouts, cost and hub bullwhip."""
    metrics = (
        (PRIMARY_METRIC, "retailer stockout days", 1),
        (COST_METRIC, "cost", 0),
        ("bullwhip_hub", "hub bullwhip", 1),
    )
    header = ["Policy", "n"] + [
        f"{label}, {chain.value}" for _, label, _ in metrics for chain in chains
    ]
    lines = [_markdown_row(header), _markdown_row(["---"] * len(header))]
    for policy in sorted(set(cells.index.get_level_values("policy"))):
        first = _cell(cells, policy, chains[0])
        values = [policy, str(int(first[f"{PRIMARY_METRIC}_count"]))]
        for metric, _, digits in metrics:
            values += [_mean_sd(_cell(cells, policy, chain), metric, digits) for chain in chains]
        lines.append(_markdown_row(values))
    return "\n".join(lines) + "\n"


def decomposition_table(chains: pd.DataFrame) -> str:
    """Paired contrasts per policy: stockout days, cost without order fees, total cost."""
    header = ["Policy", "Contrast", "n"]
    for _, label, _ in DECOMPOSITION_METRICS:
        header += [f"{label}: mean diff", "median diff [95 % CI]", "p", "r"]
    lines = [_markdown_row(header), _markdown_row(["---"] * len(header))]
    for policy in sorted(set(chains["policy"])):
        for contrast in CHAIN_CONTRASTS:
            values = _decomposition_cells(chains, str(policy), contrast.name)
            if values is not None:
                lines.append(_markdown_row([str(policy), contrast.name, *values]))
    return "\n".join(lines) + "\n"


def _decomposition_cells(chains: pd.DataFrame, policy: str, contrast: str) -> list[str] | None:
    values: list[str] = []
    for metric, _, digits in DECOMPOSITION_METRICS:
        row = _contrast_row(chains, policy, contrast, metric)
        if row is None:
            return None
        values += _contrast_cells(row, digits)
    pairs = _contrast_row(chains, policy, contrast, PRIMARY_METRIC)
    return [str(int(pairs["n_pairs"])), *values] if pairs is not None else None


def _contrast_row(
    chains: pd.DataFrame, policy: str, contrast: str, metric: str
) -> pd.Series | None:
    matches = chains[
        (chains["policy"] == policy)
        & (chains["contrast"] == contrast)
        & (chains["metric"] == metric)
    ]
    return matches.iloc[0] if len(matches) == 1 else None


def _contrast_cells(row: pd.Series, digits: int) -> list[str]:
    mean_difference = row["mean_first"] - row["mean_second"]
    interval = f"[{row['ci_low']:,.{digits}f}, {row['ci_high']:,.{digits}f}]"
    return [
        f"{mean_difference:,.{digits}f}",
        f"{row['median_difference']:,.{digits}f} {interval}",
        f"{row['p_value']:.2g}",
        f"{row['rank_biserial']:.2f}",
    ]


def _markdown_row(values: list[str]) -> str:
    return "| " + " | ".join(values) + " |"


def _cell(cells: pd.DataFrame, policy: str, chain: ChainKind) -> pd.Series:
    row = cells.xs((policy, chain.value))
    if not isinstance(row, pd.Series):
        raise TypeError(f"expected one summary row for {policy} in {chain.value}")
    return row


def _mean_sd(row: pd.Series, metric: str, digits: int = 1) -> str:
    return f"{row[f'{metric}_mean']:,.{digits}f} ± {row[f'{metric}_std']:,.{digits}f}"


def analyse(run_dir: Path, rng: np.random.Generator) -> dict[str, pd.DataFrame]:
    """Write summary.csv, chain_comparison.csv, policy_comparison.csv and headline.md."""
    episodes = with_inventory_cost(pd.read_csv(run_dir / "episodes.csv"))
    tables = {
        "summary": summarise(episodes),
        "chain_comparison": chain_comparisons(episodes, rng),
        "policy_comparison": policy_comparisons(episodes, rng),
    }
    for name, table in tables.items():
        table.to_csv(run_dir / f"{name}.csv", index=False)
    if not _headline_focus(tables["chain_comparison"]).empty:
        headline = headline_table(tables["summary"], tables["chain_comparison"])
        (run_dir / "headline.md").write_text(headline, encoding="utf-8")
    return tables
