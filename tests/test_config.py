from pathlib import Path

import pytest
import yaml
from hypothesis import given
from hypothesis import strategies as st

from bullwhip_bench.config import (
    CapitalIsland,
    ChainConfig,
    ConfigError,
    NonCapitalIsland,
    RunConfig,
    dump_config,
    load_config,
)

VALID = {
    "name": "smoke",
    "seed": 0,
    "output_dir": "runs",
    "chain": {"hub_island": "Tenerife", "destination_island": "La Gomera"},
}

run_configs = st.builds(
    RunConfig,
    name=st.from_regex(r"[A-Za-z0-9_.-]{1,20}", fullmatch=True),
    seed=st.integers(min_value=0, max_value=2**32 - 1),
    output_dir=st.from_regex(r"[a-z]{1,8}(/[a-z]{1,8}){0,2}", fullmatch=True).map(Path),
    chain=st.builds(
        ChainConfig,
        hub_island=st.sampled_from(CapitalIsland),
        destination_island=st.sampled_from(NonCapitalIsland),
    ),
)


def test_smoke_config_is_valid(smoke_config_path: Path) -> None:
    config = load_config(smoke_config_path)

    assert config.name == "smoke"
    assert config.chain.hub_island is CapitalIsland.GRAN_CANARIA


@given(config=run_configs)
def test_dump_then_load_round_trips(
    tmp_path_factory: pytest.TempPathFactory, config: RunConfig
) -> None:
    path = tmp_path_factory.mktemp("cfg") / "config.yaml"
    path.write_text(dump_config(config), encoding="utf-8")

    assert load_config(path) == config


@pytest.mark.parametrize(
    "override",
    [
        {"seed": -1},
        {"seed": 2**32},
        {"name": ""},
        {"name": "has space"},
        {"unknown_field": 1},
        {"chain": {"hub_island": "Lanzarote", "destination_island": "La Palma"}},
        {"chain": {"hub_island": "Tenerife", "destination_island": "Gran Canaria"}},
    ],
)
def test_invalid_config_is_rejected(tmp_path: Path, override: dict[str, object]) -> None:
    path = tmp_path / "bad.yaml"
    path.write_text(yaml.safe_dump({**VALID, **override}), encoding="utf-8")

    with pytest.raises(ConfigError, match="invalid config"):
        load_config(path)


def test_missing_file_is_reported(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="not found"):
        load_config(tmp_path / "absent.yaml")


def test_non_mapping_yaml_is_reported(tmp_path: Path) -> None:
    path = tmp_path / "list.yaml"
    path.write_text("- 1\n- 2\n", encoding="utf-8")

    with pytest.raises(ConfigError, match="mapping"):
        load_config(path)


def test_config_is_immutable() -> None:
    config = RunConfig.model_validate(VALID)

    with pytest.raises(ValueError, match="frozen"):
        config.seed = 1  # type: ignore[misc]
