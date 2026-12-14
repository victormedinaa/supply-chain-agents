"""Figures of an experiment, written as PNG files.

Colours follow the entity: each registered policy and each chain keeps one
slot of a fixed categorical palette across every figure.
"""

from pathlib import Path

import numpy as np
import pandas as pd
from matplotlib.axes import Axes
from matplotlib.figure import Figure

from bullwhip_bench.analysis import (
    CHAIN_CONTRASTS,
    COST_METRIC,
    HEADLINE_DEMAND,
    HEADLINE_RELIABILITY,
    PRIMARY_METRIC,
    TOTAL_CONTRAST,
)
from bullwhip_bench.chain import Role
from bullwhip_bench.config import ChainKind

PALETTE = (
    "#257de0",
    "#f47230",
    "#00b894",
    "#f2a600",
    "#ee7fac",
    "#008a17",
    "#6a4ce2",
    "#ec4647",
    "#0b8f9c",
)
POLICY_ORDER = (
    "periodic_base_stock",
    "base_stock",
    "s_S",
    "sterman",
    "ma_order_up_to",
    "shared_pos_order_up_to",
    "random",
    "llm_local",
    "llm_shared_pos",
)
OTHER_COLOUR = "#666666"
DEMAND_COLOUR = "#9c9c9c"
TEXT_COLOUR = "#191919"
GRID_COLOUR = "#e7e7e7"
CHAIN_COLOURS = {
    ChainKind.DOUBLE_INSULAR.value: PALETTE[0],
    ChainKind.LAND_CONTROL.value: PALETTE[2],
    ChainKind.CONTROL.value: PALETTE[1],
}
ROLE_COLOURS = {
    Role.RETAILER.value: PALETTE[0],
    Role.DISTRIBUTOR.value: PALETTE[1],
    Role.HUB.value: PALETTE[2],
}
TRAJECTORY_POLICIES = ("periodic_base_stock", "sterman", "shared_pos_order_up_to", "llm_local")
FLOOR_POLICY = "random"
SMOOTHING_DAYS = 7
NORMAL_95 = 1.96
DPI = 150


def policy_colour(policy: str) -> str:
    """Fixed colour of a policy; external policies are grey."""
    return PALETTE[POLICY_ORDER.index(policy)] if policy in POLICY_ORDER else OTHER_COLOUR


def _ordered(policies: pd.Series) -> list[str]:
    present = set(policies)
    known = [policy for policy in POLICY_ORDER if policy in present]
    return known + sorted(present - set(known))


def _style(axes: Axes) -> None:
    axes.grid(axis="y", color=GRID_COLOUR, linewidth=0.8)
    axes.set_axisbelow(True)
    for side in ("top", "right"):
        axes.spines[side].set_visible(False)
    axes.tick_params(colors=TEXT_COLOUR, labelsize=8)


def _headline(frame: pd.DataFrame) -> pd.DataFrame:
    focus = (frame["demand"] == HEADLINE_DEMAND) & (
        frame["reliability_scale"] == HEADLINE_RELIABILITY
    )
    return frame[focus]


def plot_order_trajectories(trajectories: pd.DataFrame, warmup_days: int, path: Path) -> None:
    """Seven-day mean of orders per stage over the measured season, one panel per policy."""
    data = _headline(trajectories)
    data = data[(data["chain"] == ChainKind.DOUBLE_INSULAR.value) & (data["day"] >= warmup_days)]
    data = data.assign(day=data["day"] - warmup_days)
    policies = [policy for policy in TRAJECTORY_POLICIES if policy in set(data["policy"])]
    figure = Figure(figsize=(8, 2.2 * len(policies)))
    panels = figure.subplots(len(policies), 1, sharex=True, squeeze=False)
    for axes, policy in zip(panels[:, 0], policies, strict=True):
        _plot_policy_orders(axes, data[data["policy"] == policy])
        axes.set_title(policy, fontsize=9, loc="left", color=TEXT_COLOUR)
    handles, labels = panels[0, 0].get_legend_handles_labels()
    figure.legend(handles, labels, frameon=False, fontsize=8, ncol=4, loc="lower center")
    panels[-1, 0].set_xlabel("day of the measured year", fontsize=8)
    figure.supylabel(f"units per day, {SMOOTHING_DAYS}-day mean", fontsize=8)
    figure.suptitle("Orders per stage, double-insular chain, seasonal demand, seed 0", fontsize=10)
    _save(figure, path, bottom_margin=0.07)


def _plot_policy_orders(axes: Axes, frame: pd.DataFrame) -> None:
    retail = frame[frame["role"] == Role.RETAILER.value]
    days = retail["day"].to_numpy()
    smoothed_demand = retail["retail_demand"].rolling(SMOOTHING_DAYS).mean()
    axes.plot(days, smoothed_demand, color=DEMAND_COLOUR, linewidth=2, label="retail demand")
    for role, colour in ROLE_COLOURS.items():
        stage = frame[frame["role"] == role]
        if not stage.empty:
            smoothed = stage["order"].rolling(SMOOTHING_DAYS).mean()
            axes.plot(stage["day"], smoothed, color=colour, linewidth=1.5, label=f"{role} orders")
    _style(axes)


def _present_chains(data: pd.DataFrame) -> list[str]:
    present = set(data["chain"])
    return [chain for chain in CHAIN_COLOURS if chain in present]


def plot_stockout_days(summary: pd.DataFrame, path: Path) -> None:
    """Mean retailer stockout days per policy and chain, 95 % normal CI."""
    data = _headline(summary)
    policies = _ordered(data["policy"])
    chains = _present_chains(data)
    positions = np.arange(len(policies))
    width = 0.8 / len(chains)
    figure = Figure(figsize=(8, 3.6))
    axes = figure.subplots()
    for slot, chain in enumerate(chains):
        offset = (slot - (len(chains) - 1) / 2) * width
        colour = CHAIN_COLOURS[chain]
        rows = data[data["chain"] == chain].set_index("policy").reindex(policies)
        mean = rows[f"{PRIMARY_METRIC}_mean"].to_numpy()
        spread = rows[f"{PRIMARY_METRIC}_std"] / np.sqrt(rows[f"{PRIMARY_METRIC}_count"])
        label = chain.replace("_", "-")
        axes.bar(positions + offset, mean, width * 0.95, color=colour, label=label)
        axes.errorbar(
            positions + offset,
            mean,
            yerr=NORMAL_95 * spread.to_numpy(),
            fmt="none",
            ecolor=TEXT_COLOUR,
            linewidth=1,
        )
    axes.set_xticks(positions, policies, rotation=20, ha="right")
    axes.set_ylabel("retailer stockout days per year", fontsize=8)
    axes.legend(frameon=False, fontsize=8)
    axes.set_title(
        "Retailer stockout days, seasonal demand, base reliability", fontsize=10, loc="left"
    )
    _style(axes)
    _save(figure, path)


def plot_bullwhip_by_echelon(summary: pd.DataFrame, path: Path) -> None:
    """Mean bullwhip ratio per stage and policy, one panel per chain, log scale."""
    data = _headline(summary)
    chains = _present_chains(data)
    figure = Figure(figsize=(4.5 * len(chains), 3.6))
    panels = figure.subplots(1, len(chains), sharey=True, squeeze=False)[0]
    for axes, chain in zip(panels, chains, strict=True):
        rows = data[data["chain"] == chain]
        roles = _roles_with_bullwhip(rows)
        for policy in _ordered(rows["policy"]):
            row = rows[rows["policy"] == policy].iloc[0]
            values = [row[f"bullwhip_{role}_mean"] for role in roles]
            colour = policy_colour(policy)
            axes.plot(roles, values, marker="o", markersize=5, color=colour, label=policy)
        axes.set_yscale("log")
        axes.axhline(1.0, color=DEMAND_COLOUR, linewidth=1)
        axes.set_title(chain.replace("_", "-"), fontsize=9, loc="left")
        _style(axes)
    panels[0].set_ylabel("Var(orders) / Var(retail demand)", fontsize=8)
    panels[-1].legend(frameon=False, fontsize=7, loc="upper left", bbox_to_anchor=(1.0, 1.0))
    figure.suptitle("Bullwhip ratio by stage, seasonal demand, base reliability", fontsize=10)
    _save(figure, path)


def _roles_with_bullwhip(rows: pd.DataFrame) -> list[str]:
    columns = {role.value: f"bullwhip_{role.value}_mean" for role in Role}
    return [role for role, column in columns.items() if rows[column].notna().any()]


def plot_reliability_sensitivity(chains: pd.DataFrame, path: Path) -> None:
    """Median paired stockout-day difference, double minus control, by reliability scale.

    The random floor is left out: its intervals span hundreds of days and hide the rest.
    """
    data = chains[
        (chains["metric"] == PRIMARY_METRIC)
        & (chains["contrast"] == TOTAL_CONTRAST)
        & (chains["demand"] == HEADLINE_DEMAND)
        & (chains["policy"] != FLOOR_POLICY)
    ]
    figure = Figure(figsize=(7, 3.6))
    axes = figure.subplots()
    for policy in _ordered(data["policy"]):
        rows = data[data["policy"] == policy].sort_values("reliability_scale")
        centre = rows["median_difference"].to_numpy()
        errors = np.vstack([centre - rows["ci_low"], rows["ci_high"] - centre])
        axes.errorbar(
            rows["reliability_scale"],
            centre,
            yerr=errors,
            marker="o",
            markersize=5,
            capsize=3,
            color=policy_colour(policy),
            label=policy,
        )
    axes.axhline(0.0, color=DEMAND_COLOUR, linewidth=1)
    axes.set_xlabel(
        "reliability scale (multiplies cancellation and delay probabilities)", fontsize=8
    )
    axes.set_ylabel("extra retailer stockout days", fontsize=8)
    axes.set_title(
        "Double minus control, seasonal demand, median and 95 % bootstrap CI",
        fontsize=10,
        loc="left",
    )
    axes.legend(frameon=False, fontsize=7, loc="upper left", bbox_to_anchor=(1.0, 1.0))
    _style(axes)
    _save(figure, path)


CONTRAST_COLOURS = {
    contrast.name: colour
    for contrast, colour in zip(
        CHAIN_CONTRASTS, (TEXT_COLOUR, PALETTE[2], PALETTE[0]), strict=True
    )
}
DECOMPOSITION_PANELS = ((PRIMARY_METRIC, "retailer stockout days"), (COST_METRIC, "cost"))


def plot_decomposition(chains: pd.DataFrame, path: Path) -> None:
    """Median paired difference per policy for each chain contrast, 95 % bootstrap CI.

    The random floor is left out for the same reason as in the reliability sweep.
    """
    data = _headline(chains)
    data = data[data["policy"] != FLOOR_POLICY]
    policies = _ordered(data["policy"])
    positions = np.arange(len(policies))
    contrasts = [name for name in CONTRAST_COLOURS if name in set(data["contrast"])]
    width = 0.8 / len(contrasts)
    figure = Figure(figsize=(10, 3.8))
    panels = figure.subplots(1, len(DECOMPOSITION_PANELS))
    for axes, (metric, label) in zip(panels, DECOMPOSITION_PANELS, strict=True):
        for slot, contrast in enumerate(contrasts):
            rows = data[(data["metric"] == metric) & (data["contrast"] == contrast)]
            rows = rows.set_index("policy").reindex(policies)
            centre = rows["median_difference"].to_numpy()
            errors = np.vstack([centre - rows["ci_low"], rows["ci_high"] - centre])
            axes.errorbar(
                positions + (slot - (len(contrasts) - 1) / 2) * width,
                centre,
                yerr=errors,
                fmt="o",
                markersize=5,
                capsize=3,
                color=CONTRAST_COLOURS[contrast],
                label=contrast.replace("_", " "),
            )
        axes.axhline(0.0, color=DEMAND_COLOUR, linewidth=1)
        axes.set_xticks(positions, policies, rotation=20, ha="right")
        axes.set_ylabel(f"paired difference in {label}", fontsize=8)
        _style(axes)
    panels[0].legend(frameon=False, fontsize=8)
    figure.suptitle(
        "Chain contrasts, seasonal demand, base reliability, median paired difference and 95 % CI",
        fontsize=10,
    )
    _save(figure, path)


def _save(figure: Figure, path: Path, bottom_margin: float = 0.0) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    figure.tight_layout(rect=(0.0, bottom_margin, 1.0, 1.0))
    figure.savefig(path, dpi=DPI)


def write_figures(
    tables: dict[str, pd.DataFrame], trajectories: pd.DataFrame, warmup_days: int, directory: Path
) -> list[Path]:
    """Write every figure the tables support and return their paths."""
    written = []
    if not _headline(trajectories).empty:
        written.append(directory / "order_trajectories.png")
        plot_order_trajectories(trajectories, warmup_days, written[-1])
    summary, chains = tables["summary"], tables["chain_comparison"]
    if not _headline(summary).empty:
        written += [directory / "stockout_days.png", directory / "bullwhip_by_echelon.png"]
        plot_stockout_days(summary, written[-2])
        plot_bullwhip_by_echelon(summary, written[-1])
    if not _headline(chains).empty:
        written.append(directory / "chain_decomposition.png")
        plot_decomposition(chains, written[-1])
    if not chains.empty and (chains["contrast"] == TOTAL_CONTRAST).any():
        written.append(directory / "reliability_sensitivity.png")
        plot_reliability_sensitivity(chains, written[-1])
    return written
