import numpy as np
import pandas as pd
import pytest

from bullwhip_bench.analysis import (
    chain_comparisons,
    headline_table,
    policy_comparisons,
    summarise,
    with_inventory_cost,
)


def synthetic_episodes() -> pd.DataFrame:
    rows = []
    for chain, extra in (("double_insular", 3), ("land_control", 1), ("control", 0)):
        for policy, cost in (("periodic_base_stock", 100.0), ("sterman", 150.0)):
            for seed in range(6):
                rows.append(
                    {
                        "chain": chain,
                        "demand": "seasonal",
                        "reliability_scale": 1.0,
                        "policy": policy,
                        "seed_index": seed,
                        "total_cost": cost + seed + 10 * extra,
                        "order_fees": 5.0 * extra,
                        "fill_rate": 0.9,
                        "retailer_stockout_days": seed + extra,
                        "bullwhip_retailer": 1.0,
                        "bullwhip_distributor": np.nan if chain == "control" else 2.0,
                        "bullwhip_hub": 4.0,
                    }
                )
    return pd.DataFrame(rows)


def test_chain_comparison_pairs_by_seed() -> None:
    table = chain_comparisons(synthetic_episodes(), np.random.default_rng(0))

    primary = table[(table["metric"] == "retailer_stockout_days") & (table["policy"] == "sterman")]
    by_contrast = primary.set_index("contrast")
    assert by_contrast.loc["total", "median_difference"] == pytest.approx(3.0)
    assert by_contrast.loc["extra_stage", "median_difference"] == pytest.approx(1.0)
    assert by_contrast.loc["sea_leg", "median_difference"] == pytest.approx(2.0)
    assert by_contrast.loc["total", "rank_biserial"] == pytest.approx(1.0)
    assert set(primary["n_pairs"]) == {6}


def test_contrast_means_add_up_to_the_total() -> None:
    table = chain_comparisons(synthetic_episodes(), np.random.default_rng(0))

    costs = table[(table["metric"] == "total_cost") & (table["policy"] == "periodic_base_stock")]
    difference = (costs["mean_first"] - costs["mean_second"]).set_axis(costs["contrast"])
    assert difference["total"] == pytest.approx(difference["extra_stage"] + difference["sea_leg"])
    assert difference["total"] == pytest.approx(30.0)


def test_contrasts_without_both_chains_are_skipped() -> None:
    episodes = synthetic_episodes()
    episodes = episodes[episodes["chain"] != "land_control"]

    table = chain_comparisons(episodes, np.random.default_rng(0))

    assert set(table["contrast"]) == {"total"}


def test_policy_comparison_is_relative_to_the_baseline() -> None:
    table = policy_comparisons(synthetic_episodes(), np.random.default_rng(0))

    costs = table[table["metric"] == "total_cost"]
    assert set(costs["policy"]) == {"sterman"}
    assert costs["median_difference"].tolist() == [50.0, 50.0, 50.0]


def test_summary_and_headline_report_means() -> None:
    episodes = with_inventory_cost(synthetic_episodes())
    summary = summarise(episodes)
    headline = headline_table(summary, chain_comparisons(episodes, np.random.default_rng(0)))

    base = summary[(summary["policy"] == "periodic_base_stock") & (summary["chain"] == "control")]
    assert base["retailer_stockout_days_mean"].item() == pytest.approx(2.5)
    assert "| periodic_base_stock | 6 | 5.5 ± 1.9 | 3.5 ± 1.9 | 2.5 ± 1.9 |" in headline
    sea_leg_row = (
        "| periodic_base_stock | sea_leg | 6 | 2.0 | 2.0 [2.0, 2.0] | 0.031 | 1.00 "
        "| 10 | 10 [10, 10] | 0.031 | 1.00 | 20 | 20 [20, 20] | 0.031 | 1.00 |"
    )
    assert sea_leg_row in headline


def test_fee_free_cost_removes_order_fees() -> None:
    episodes = with_inventory_cost(synthetic_episodes())

    table = chain_comparisons(episodes, np.random.default_rng(0))

    fee_free = table[(table["metric"] == "inventory_cost") & (table["contrast"] == "total")]
    assert fee_free["median_difference"].tolist() == [15.0, 15.0]
    np.testing.assert_allclose(
        episodes["inventory_cost"], episodes["total_cost"] - episodes["order_fees"]
    )
