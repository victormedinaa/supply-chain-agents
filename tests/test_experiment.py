from pathlib import Path

import numpy as np

from bullwhip_bench.config import ChainKind, DemandKind, load_config
from bullwhip_bench.experiment import run_experiment
from bullwhip_bench.llm.stub import StubChat


def test_both_chains_see_the_same_demand(smoke_config_path: Path) -> None:
    config = load_config(smoke_config_path)
    experiment = config.experiment.model_copy(update={"policies": ("base_stock",)})
    tables = run_experiment(config.model_copy(update={"experiment": experiment}), StubChat())

    retail = tables.trajectories[tables.trajectories["role"] == "retailer"]
    by_chain = {
        chain: frame["retail_demand"].to_numpy() for chain, frame in retail.groupby("chain")
    }
    np.testing.assert_array_equal(by_chain["double_insular"], by_chain["control"])


def test_llm_cells_use_the_configured_number_of_seeds(smoke_config_path: Path) -> None:
    config = load_config(smoke_config_path)
    experiment = config.experiment.model_copy(
        update={
            "policies": ("llm_local",),
            "chains": (ChainKind.CONTROL,),
            "demands": (DemandKind.FLAT,),
        }
    )
    tables = run_experiment(config.model_copy(update={"experiment": experiment}), StubChat())

    assert len(tables.episodes) == config.experiment.llm_evaluation_seeds
    days = config.simulation.horizon_days + config.simulation.warmup_days
    assert tables.episodes["decisions"].iloc[0] == 2 * days
