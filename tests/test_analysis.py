import numpy as np
import pandas as pd
import pytest

from bullwhip_bench.analysis import (
    chain_comparisons,
    headline_table,
    policy_comparisons,
    summarise,
)


def synthetic_episodes() -> pd.DataFrame:
    rows = []
    for chain, extra in (("double_insular", 3), ("control", 0)):
        for policy, cost in (("base_stock", 100.0), ("sterman", 150.0)):
            for seed in range(6):
                rows.append(
                    {
                        "chain": chain,
                        "demand": "seasonal",
                        "reliability_scale": 1.0,
                        "policy": policy,
                        "seed_index": seed,
                        "total_cost": cost + seed,
                        "fill_rate": 0.9,
                        "retailer_stockout_days": seed + extra,
                        "bullwhip_retailer": 1.0,
                        "bullwhip_distributor": 2.0 if chain == "double_insular" else np.nan,
                        "bullwhip_hub": 4.0,
                    }
                )
    return pd.DataFrame(rows)


def test_chain_comparison_pairs_by_seed() -> None:
    table = chain_comparisons(synthetic_episodes(), np.random.default_rng(0))

    primary = table[(table["metric"] == "retailer_stockout_days") & (table["policy"] == "sterman")]
    assert primary["median_difference"].item() == pytest.approx(3.0)
    assert primary["rank_biserial"].item() == pytest.approx(1.0)
    assert primary["n_pairs"].item() == 6


def test_policy_comparison_is_relative_to_base_stock() -> None:
    table = policy_comparisons(synthetic_episodes(), np.random.default_rng(0))

    costs = table[table["metric"] == "total_cost"]
    assert set(costs["policy"]) == {"sterman"}
    assert costs["median_difference"].tolist() == [50.0, 50.0]


def test_summary_and_headline_report_means() -> None:
    episodes = synthetic_episodes()
    summary = summarise(episodes)
    headline = headline_table(summary, chain_comparisons(episodes, np.random.default_rng(0)))

    base = summary[(summary["policy"] == "base_stock") & (summary["chain"] == "control")]
    assert base["retailer_stockout_days_mean"].item() == pytest.approx(2.5)
    assert "| base_stock | 6 | 5.5 ± 1.9 | 2.5 ± 1.9 | 3.0 [3.0, 3.0]" in headline
