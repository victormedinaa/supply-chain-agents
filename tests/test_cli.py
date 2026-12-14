import json
from pathlib import Path

import pandas as pd
import pytest

from bullwhip_bench.cli import EXIT_FAILURE, EXIT_OK, EXIT_USAGE, main
from bullwhip_bench.run_record import METADATA_FILENAME, RESOLVED_CONFIG_FILENAME

REPO_ROOT = Path(__file__).resolve().parent.parent


def run_smoke(config: Path, output: Path, *extra: str) -> int:
    return main(["run", "--config", str(config), "--output-dir", str(output), *extra])


def test_smoke_run_writes_tables_and_record(smoke_config_path: Path, tmp_path: Path) -> None:
    assert run_smoke(smoke_config_path, tmp_path) == EXIT_OK

    run_dir = tmp_path / "smoke"
    episodes = pd.read_csv(run_dir / "episodes.csv")
    assert json.loads((run_dir / METADATA_FILENAME).read_text(encoding="utf-8"))["seed"] == 0
    assert (run_dir / RESOLVED_CONFIG_FILENAME).is_file()
    assert set(episodes["policy"]) >= {"base_stock", "llm_local", "llm_shared_pos"}
    assert set(episodes["chain"]) == {"double_insular", "land_control", "control"}
    llm = episodes[episodes["policy"] == "llm_local"]
    assert (llm["decisions"] > 0).all()
    assert len(pd.read_csv(run_dir / "trajectories.csv.gz")) > 0


def test_external_policy_runs_through_the_cli(smoke_config_path: Path, tmp_path: Path) -> None:
    policy = f"{REPO_ROOT / 'examples' / 'order_what_arrives.py'}:OrderWhatArrives"

    assert run_smoke(smoke_config_path, tmp_path, "--policies", f"base_stock,{policy}") == EXIT_OK

    episodes = pd.read_csv(tmp_path / "smoke" / "episodes.csv")
    assert set(episodes["policy"]) == {"base_stock", policy}
    external = episodes[episodes["policy"] == policy]
    assert external["bullwhip_retailer"].round(9).eq(1.0).all()


def test_unknown_policy_is_a_usage_error(
    smoke_config_path: Path, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    assert run_smoke(smoke_config_path, tmp_path, "--policies", "nope") == EXIT_USAGE
    assert "unknown policy" in caplog.text


def test_replay_without_cache_entry_fails_cleanly(tmp_path: Path) -> None:
    config = tmp_path / "replay.yaml"
    config.write_text(
        "\n".join(
            [
                "name: replay",
                "seed: 0",
                f"output_dir: {tmp_path}",
                "chain: {hub_island: Gran Canaria, destination_island: Fuerteventura}",
                "simulation: {horizon_days: 7, warmup_days: 0}",
                "experiment: {chains: [control], demands: [flat], policies: [llm_local],",
                "  llm_evaluation_seeds: 1, evaluation_seeds: 1,",
                "  tuning: {seeds: 1, rounds: 1, candidates_per_coordinate: 3}}",
                f"llm: {{backend: openai_compatible, cache_mode: replay, "
                f"cache_path: {tmp_path / 'empty.jsonl'}}}",
            ]
        ),
        encoding="utf-8",
    )

    assert main(["run", "--config", str(config)]) == EXIT_FAILURE


def test_missing_config_exits_with_usage_error(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    exit_code = main(["run", "--config", str(tmp_path / "absent.yaml")])

    assert exit_code == EXIT_USAGE
    assert "config file not found" in caplog.text


def test_list_policies_names_every_policy(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["list-policies"]) == EXIT_OK

    listed = capsys.readouterr().out
    for name in ("base_stock", "s_S", "sterman", "llm_local", "llm_shared_pos"):
        assert name in listed


@pytest.mark.parametrize(
    ("command", "options"),
    [
        ("run", ["--config", "--output-dir", "--cache-mode", "--policies"]),
        ("analyse", ["--run-dir", "--figures-dir", "--seed"]),
        ("fetch-tourism", ["--island", "--first-year", "--last-year", "--output"]),
    ],
)
def test_help_documents_every_option(
    command: str, options: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit) as excinfo:
        main([command, "--help"])

    help_text = capsys.readouterr().out
    assert excinfo.value.code == 0
    for option in options:
        assert option in help_text


def test_analyse_writes_tables_and_figures(smoke_config_path: Path, tmp_path: Path) -> None:
    run_smoke(smoke_config_path, tmp_path)
    figures = tmp_path / "figures"

    exit_code = main(
        ["analyse", "--run-dir", str(tmp_path / "smoke"), "--figures-dir", str(figures)]
    )

    assert exit_code == EXIT_OK
    assert (tmp_path / "smoke" / "headline.md").is_file()
    assert {path.name for path in figures.glob("*.png")} == {
        "order_trajectories.png",
        "stockout_days.png",
        "bullwhip_by_echelon.png",
        "reliability_sensitivity.png",
        "chain_decomposition.png",
    }


def test_analyse_without_run_is_a_usage_error(tmp_path: Path) -> None:
    assert main(["analyse", "--run-dir", str(tmp_path)]) == EXIT_USAGE
