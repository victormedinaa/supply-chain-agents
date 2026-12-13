"""Provenance written next to every run: resolved config, git state, seed and versions."""

import json
import platform
import re
import subprocess
from dataclasses import asdict, dataclass
from datetime import datetime
from importlib import metadata
from pathlib import Path

from bullwhip_bench.config import RunConfig, dump_config

DISTRIBUTION = "bullwhip-bench"
RESOLVED_CONFIG_FILENAME = "config.yaml"
METADATA_FILENAME = "run.json"
_REQUIREMENT_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*")


@dataclass(frozen=True)
class GitState:
    """Commit and cleanliness of the working tree a run came from."""

    sha: str
    dirty: bool


@dataclass(frozen=True)
class RunMetadata:
    """Everything needed to trace a run back to its code and environment."""

    run_name: str
    seed: int
    created_at: str
    git: GitState | None
    python_version: str
    package_versions: dict[str, str]


def read_git_state(directory: Path) -> GitState | None:
    """Return the HEAD commit of the repository containing ``directory``.

    Returns ``None`` when ``directory`` is not inside a git work tree, for
    example when the package runs from an installed wheel.
    """
    head = _git(directory, "rev-parse", "HEAD")
    if head is None:
        return None
    status = _git(directory, "status", "--porcelain", "--untracked-files=no")
    return GitState(sha=head, dirty=bool(status))


def _git(directory: Path, *args: str) -> str | None:
    completed = subprocess.run(
        ["git", *args],
        cwd=directory,
        capture_output=True,
        text=True,
        check=False,
    )
    if completed.returncode != 0:
        return None
    return completed.stdout.strip()


def package_versions() -> dict[str, str]:
    """Installed versions of this package and of each of its runtime requirements."""
    names = [DISTRIBUTION, *_runtime_requirement_names()]
    return {name: metadata.version(name) for name in sorted(set(names))}


def _runtime_requirement_names() -> list[str]:
    requirements = metadata.requires(DISTRIBUTION) or []
    runtime = [req for req in requirements if "extra ==" not in req]
    return [match.group(0) for req in runtime if (match := _REQUIREMENT_NAME.match(req))]


def collect_metadata(config: RunConfig, now: datetime, repo_dir: Path) -> RunMetadata:
    """Assemble the run metadata.

    ``now`` is injected so tests can fix it. ``repo_dir`` is where the git
    state is read; the CLI passes the package directory, so the SHA names the
    code that ran rather than the caller's working directory.
    """
    return RunMetadata(
        run_name=config.name,
        seed=config.seed,
        created_at=now.isoformat(),
        git=read_git_state(repo_dir),
        python_version=platform.python_version(),
        package_versions=package_versions(),
    )


def write_run_record(config: RunConfig, run_metadata: RunMetadata) -> Path:
    """Write the resolved config and metadata into ``config.run_dir``.

    Existing files from an earlier run with the same name are overwritten.

    Returns
    -------
    Path
        The run directory.
    """
    run_dir = config.run_dir
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / RESOLVED_CONFIG_FILENAME).write_text(dump_config(config), encoding="utf-8")
    payload = json.dumps(asdict(run_metadata), indent=2, sort_keys=True)
    (run_dir / METADATA_FILENAME).write_text(payload + "\n", encoding="utf-8")
    return run_dir
