from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from bullwhip_bench.analysis import analyse
from bullwhip_bench.cli import EXIT_OK, EXIT_USAGE, main
from bullwhip_bench.config import (
    ChainConfig,
    CostsConfig,
    EchelonCost,
    RunConfig,
    dump_config,
)
from bullwhip_bench.sensitivity import SweepError, fixed_order_cost, sweep_tables

CHAINS = (("double_insular", 3), ("land_control", 1), ("control", 0))


def sweep_costs(fee: float) -> CostsConfig:
    return CostsConfig(
        retailer=EchelonCost(holding=1.0, backorder=9.0, fixed_order=fee),
        distributor=EchelonCost(holding=0.8, backorder=3.0, fixed_order=fee),
        hub=EchelonCost(holding=0.6, backorder=3.0, fixed_order=fee),
    )


def episodes_for(fee: float) -> pd.DataFrame:
    rows = []
    for chain, extra in CHAINS:
        for policy, holding in (("periodic_base_stock", 100.0), ("s_S", 60.0 + fee)):
            for seed in range(6):
                rows.append(
                    {
                        "chain": chain,
                        "demand": "seasonal",
                        "reliability_scale": 1.0,
                        "policy": policy,
                        "seed_index": seed,
                        "total_cost": holding + 2 * fee + seed + 10 * extra,
                        "order_fees": 2 * fee,
                        "fill_rate": 0.9,
                        "retailer_stockout_days": seed + extra,
                        "bullwhip_retailer": 1.0,
                        "bullwhip_hub": 2.0,
                    }
                )
    return pd.DataFrame(rows)


def analysed_run(root: Path, fee: float) -> Path:
    config = RunConfig(
        name=f"fee_{fee:g}",
        seed=0,
        output_dir=root,
        chain=ChainConfig(hub_island="Gran Canaria", destination_island="Fuerteventura"),
        costs=sweep_costs(fee),
    )
    run_dir = config.run_dir
    run_dir.mkdir(parents=True)
    (run_dir / "config.yaml").write_text(dump_config(config), encoding="utf-8")
    episodes_for(fee).to_csv(run_dir / "episodes.csv", index=False)
    analyse(run_dir, np.random.default_rng(0))
    return run_dir


def test_ranking_follows_the_fixed_order_cost(tmp_path: Path) -> None:
    run_dirs = [analysed_run(tmp_path, fee) for fee in (10.0, 50.0)]

    ranking = sweep_tables(run_dirs)["policy_ranking"]

    cheapest = ranking[ranking["cost_rank"] == 1]
    assert set(cheapest[cheapest["fixed_order_cost"] == 10.0]["policy"]) == {"s_S"}
    assert set(cheapest[cheapest["fixed_order_cost"] == 50.0]["policy"]) == {"periodic_base_stock"}
    base = ranking[(ranking["policy"] == "periodic_base_stock") & (ranking["chain"] == "control")]
    expected = 2 * 10.0 / (100.0 + 2 * 10.0 + 2.5)
    assert base["order_fee_share"].iloc[0] == pytest.approx(expected)


def test_chain_contrasts_carry_direction_and_significance(tmp_path: Path) -> None:
    run_dirs = [analysed_run(tmp_path, fee) for fee in (10.0, 25.0)]

    contrasts = sweep_tables(run_dirs)["chain_contrasts"]

    sea = contrasts[(contrasts["contrast"] == "sea_leg") & (contrasts["metric"] == "total_cost")]
    assert set(sea["direction"]) == {"higher"}
    assert sea["significant"].all()
    assert sorted(sea["fixed_order_cost"].unique()) == [10.0, 25.0]


def test_sweep_rejects_repeated_costs(tmp_path: Path) -> None:
    first = analysed_run(tmp_path / "a", 10.0)
    second = analysed_run(tmp_path / "b", 10.0)

    with pytest.raises(SweepError, match="differ"):
        sweep_tables([first, second])


def test_stage_specific_costs_are_rejected() -> None:
    config = RunConfig(
        name="mixed",
        seed=0,
        output_dir=Path("runs"),
        chain=ChainConfig(hub_island="Gran Canaria", destination_island="Fuerteventura"),
    ).model_copy(
        update={
            "costs": CostsConfig().model_copy(
                update={"hub": EchelonCost(holding=1.0, backorder=1.0)}
            )
        }
    )

    with pytest.raises(SweepError, match="stage-specific"):
        fixed_order_cost(config)


def test_cli_writes_the_sweep_report(tmp_path: Path) -> None:
    run_dirs = [str(analysed_run(tmp_path, fee)) for fee in (10.0, 25.0, 50.0)]
    output = tmp_path / "sweep"

    assert (
        main(["compare-order-costs", "--run-dirs", *run_dirs, "--output-dir", str(output)])
        == EXIT_OK
    )

    report = (output / "order_cost_sensitivity.md").read_text(encoding="utf-8")
    assert "| K = 10 | K = 25 | K = 50 |" in report
    assert (
        main(["compare-order-costs", "--run-dirs", run_dirs[0], "--output-dir", str(output)])
        == EXIT_USAGE
    )
