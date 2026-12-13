import json
import subprocess
from datetime import UTC, datetime
from pathlib import Path

import pydantic

from bullwhip_bench.config import RunConfig, load_config
from bullwhip_bench.run_record import (
    METADATA_FILENAME,
    RESOLVED_CONFIG_FILENAME,
    collect_metadata,
    package_versions,
    read_git_state,
    write_run_record,
)

FIXED_NOW = datetime(2026, 1, 1, tzinfo=UTC)


def make_config(output_dir: Path) -> RunConfig:
    return RunConfig.model_validate(
        {
            "name": "unit",
            "seed": 7,
            "output_dir": str(output_dir),
            "chain": {"hub_island": "Gran Canaria", "destination_island": "El Hierro"},
        }
    )


def git(directory: Path, *args: str) -> str:
    identity = ["-c", "user.name=test", "-c", "user.email=test@example.invalid"]
    completed = subprocess.run(
        ["git", *identity, *args], cwd=directory, capture_output=True, text=True, check=True
    )
    return completed.stdout.strip()


def test_git_state_reports_head_and_dirtiness(tmp_path: Path) -> None:
    git(tmp_path, "init", "-q")
    tracked = tmp_path / "tracked.txt"
    tracked.write_text("a", encoding="utf-8")
    git(tmp_path, "add", "tracked.txt")
    git(tmp_path, "commit", "-q", "-m", "init")
    head = git(tmp_path, "rev-parse", "HEAD")

    clean = read_git_state(tmp_path)
    tracked.write_text("b", encoding="utf-8")
    dirty = read_git_state(tmp_path)

    assert clean is not None
    assert clean.sha == head
    assert not clean.dirty
    assert dirty is not None
    assert dirty.dirty


def test_git_state_is_none_outside_a_repository(tmp_path: Path) -> None:
    assert read_git_state(tmp_path) is None


def test_package_versions_cover_runtime_requirements() -> None:
    versions = package_versions()

    assert versions["pydantic"] == pydantic.VERSION
    assert {"bullwhip-bench", "pyyaml"} <= versions.keys()


def test_run_record_holds_resolved_config_and_metadata(tmp_path: Path) -> None:
    config = make_config(tmp_path / "runs")

    run_dir = write_run_record(config, collect_metadata(config, FIXED_NOW, tmp_path))

    assert run_dir == tmp_path / "runs" / "unit"
    assert load_config(run_dir / RESOLVED_CONFIG_FILENAME) == config
    record = json.loads((run_dir / METADATA_FILENAME).read_text(encoding="utf-8"))
    assert record["seed"] == 7
    assert record["created_at"] == "2026-01-01T00:00:00+00:00"
    assert record["git"] is None
    assert "pydantic" in record["package_versions"]


def test_run_record_is_idempotent(tmp_path: Path) -> None:
    config = make_config(tmp_path / "runs")
    run_metadata = collect_metadata(config, FIXED_NOW, tmp_path)

    first_dir = write_run_record(config, run_metadata)
    first = {p.name: p.read_bytes() for p in first_dir.iterdir()}
    write_run_record(config, run_metadata)
    second = {p.name: p.read_bytes() for p in first_dir.iterdir()}

    assert first == second
