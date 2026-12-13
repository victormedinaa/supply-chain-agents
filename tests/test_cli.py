import json
from pathlib import Path

import pytest

from bullwhip_bench.cli import EXIT_OK, EXIT_USAGE, main
from bullwhip_bench.run_record import METADATA_FILENAME, RESOLVED_CONFIG_FILENAME


def test_smoke_writes_run_record(smoke_config_path: Path, tmp_path: Path) -> None:
    exit_code = main(["smoke", "--config", str(smoke_config_path), "--output-dir", str(tmp_path)])

    run_dir = tmp_path / "smoke"
    assert exit_code == EXIT_OK
    assert (run_dir / RESOLVED_CONFIG_FILENAME).is_file()
    assert json.loads((run_dir / METADATA_FILENAME).read_text(encoding="utf-8"))["seed"] == 0


def test_missing_config_exits_with_usage_error(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    exit_code = main(["smoke", "--config", str(tmp_path / "absent.yaml")])

    assert exit_code == EXIT_USAGE
    assert "config file not found" in caplog.text


def test_help_documents_every_option(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as excinfo:
        main(["smoke", "--help"])

    help_text = capsys.readouterr().out
    assert excinfo.value.code == 0
    assert "--config" in help_text
    assert "--output-dir" in help_text
