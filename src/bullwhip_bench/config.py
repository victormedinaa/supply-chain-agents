"""Run configuration, loaded from YAML and validated with pydantic."""

from enum import StrEnum
from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError


class CapitalIsland(StrEnum):
    """Capital islands that host the port hub of the chain."""

    GRAN_CANARIA = "Gran Canaria"
    TENERIFE = "Tenerife"


class NonCapitalIsland(StrEnum):
    """Non-capital islands that the distributor and retailer serve."""

    LANZAROTE = "Lanzarote"
    FUERTEVENTURA = "Fuerteventura"
    LA_PALMA = "La Palma"
    LA_GOMERA = "La Gomera"
    EL_HIERRO = "El Hierro"


class ChainConfig(BaseModel):
    """Geography of the serial chain: mainland supplier, hub island, destination island."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    hub_island: CapitalIsland
    destination_island: NonCapitalIsland


class RunConfig(BaseModel):
    """Top-level configuration of one run.

    Attributes
    ----------
    name
        Run identifier; outputs go to ``output_dir / name``.
    seed
        Root seed from which every random stream of the run is derived.
    output_dir
        Directory that receives one subdirectory per run.
    chain
        Geography of the chain.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    name: str = Field(min_length=1, pattern=r"^[A-Za-z0-9_.-]+$")
    seed: int = Field(ge=0, lt=2**32)
    output_dir: Path
    chain: ChainConfig

    @property
    def run_dir(self) -> Path:
        """Directory holding this run's outputs."""
        return self.output_dir / self.name


class ConfigError(ValueError):
    """Raised when a configuration file is missing, unreadable or invalid."""


def load_config(path: Path) -> RunConfig:
    """Read and validate a run configuration.

    Raises
    ------
    ConfigError
        If the file does not exist, is not valid YAML, or fails validation.
    """
    if not path.is_file():
        raise ConfigError(f"config file not found: {path}")
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as error:
        raise ConfigError(f"config file is not valid YAML: {path}: {error}") from error
    if not isinstance(raw, dict):
        raise ConfigError(f"config file must contain a mapping at the top level: {path}")
    try:
        return RunConfig.model_validate(raw)
    except ValidationError as error:
        raise ConfigError(f"invalid config {path}:\n{error}") from error


def dump_config(config: RunConfig) -> str:
    """Serialise a configuration to YAML that :func:`load_config` reads back unchanged."""
    return yaml.safe_dump(config.model_dump(mode="json"), sort_keys=False)
