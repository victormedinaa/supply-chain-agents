"""Run configuration, loaded from YAML and validated with pydantic.

Every default below is an assumed value unless its docstring names a source;
``docs/decisions.md`` lists the sources and the date they were checked.
"""

from enum import StrEnum
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

WEEKDAYS = frozenset(range(7))
MONDAY_TO_SUNDAY = (0, 1, 2, 3, 4, 5, 6)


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


class ChainKind(StrEnum):
    """Topology of the serial chain.

    ``double_insular``: mainland supplier, hub, distributor on the destination
    island, retailer. ``control``: the single-insular chain, with the retailer
    served by truck straight from the hub, so there is neither an inter-island
    leg nor a distributor. ``land_control``: the stage-matched control, with the
    same three stages as ``double_insular`` but a land leg from the hub to the
    distributor in place of the inter-island sailing.
    """

    DOUBLE_INSULAR = "double_insular"
    CONTROL = "control"
    LAND_CONTROL = "land_control"


class DemandKind(StrEnum):
    """Retail demand process: tourism-seasonal or constant mean."""

    SEASONAL = "seasonal"
    FLAT = "flat"


class Frozen(BaseModel):
    """Base for immutable config sections that reject unknown keys."""

    model_config = ConfigDict(frozen=True, extra="forbid")


class ChainConfig(Frozen):
    """Geography of the serial chain: mainland supplier, hub island, destination island."""

    hub_island: CapitalIsland
    destination_island: NonCapitalIsland


class RouteConfig(Frozen):
    """Sailing calendar and reliability of one transport leg.

    Attributes
    ----------
    sailing_weekdays
        Weekdays with a departure, Monday = 0. Goods wait on the dock until one.
    transit_days
        Days from departure to arrival when the sailing is on time.
    order_delay_days
        Days an order takes to reach the upstream stage (information delay).
    cancellation_probability
        Probability that a scheduled sailing is cancelled; its load waits for the next.
    delay_probability
        Probability that a sailing that departs arrives late.
    max_delay_days
        A late sailing arrives a uniform 1 to ``max_delay_days`` days late.
    """

    sailing_weekdays: tuple[int, ...] = Field(min_length=1)
    transit_days: int = Field(ge=1, le=14)
    order_delay_days: int = Field(default=1, ge=1, le=7)
    cancellation_probability: float = Field(default=0.0, ge=0.0, le=1.0)
    delay_probability: float = Field(default=0.0, ge=0.0, le=1.0)
    max_delay_days: int = Field(default=1, ge=1, le=7)

    @model_validator(mode="after")
    def _weekdays_are_valid(self) -> "RouteConfig":
        if not set(self.sailing_weekdays) <= WEEKDAYS:
            raise ValueError("sailing_weekdays must be integers in 0..6 (Monday = 0)")
        return self


class RoutesConfig(Frozen):
    """The four legs. Defaults are assumed values, see ``docs/decisions.md``.

    ``land_trunk`` exists only in the stage-matched land control: a daily truck
    from the hub to a distributor on the hub island, 1 day in transit, never
    cancelled and 2 % of trips 1 day late (all assumed).
    """

    mainland: RouteConfig = RouteConfig(
        sailing_weekdays=(1, 5),
        transit_days=2,
        cancellation_probability=0.02,
        delay_probability=0.10,
        max_delay_days=2,
    )
    inter_island: RouteConfig = RouteConfig(
        sailing_weekdays=MONDAY_TO_SUNDAY,
        transit_days=1,
        cancellation_probability=0.04,
        delay_probability=0.10,
        max_delay_days=1,
    )
    local_truck: RouteConfig = RouteConfig(sailing_weekdays=MONDAY_TO_SUNDAY, transit_days=1)
    land_trunk: RouteConfig = RouteConfig(
        sailing_weekdays=MONDAY_TO_SUNDAY,
        transit_days=1,
        cancellation_probability=0.0,
        delay_probability=0.02,
        max_delay_days=1,
    )


class EchelonCost(Frozen):
    """Costs of one stage, in cost units per unit-day or per order."""

    holding: float = Field(ge=0.0)
    backorder: float = Field(ge=0.0)
    fixed_order: float = Field(default=0.0, ge=0.0)


class CostsConfig(Frozen):
    """Per-role costs. Only roles present in the chain are used.

    The distributor of the land control uses the same ``distributor`` costs as
    the double-insular distributor, so the two chains differ only in the leg.
    """

    retailer: EchelonCost = EchelonCost(holding=1.0, backorder=9.0, fixed_order=10.0)
    distributor: EchelonCost = EchelonCost(holding=0.8, backorder=3.0, fixed_order=10.0)
    hub: EchelonCost = EchelonCost(holding=0.6, backorder=3.0, fixed_order=10.0)


class DemandConfig(Frozen):
    """Daily retail demand: Poisson with a monthly seasonal index.

    Attributes
    ----------
    base_mean_per_day
        Mean daily demand in units, before the seasonal index.
    seasonality_file
        CSV of monthly tourist arrivals (columns ``month,tourists``); the index is
        each calendar month's mean divided by the mean over all months.
    """

    base_mean_per_day: float = Field(default=20.0, gt=0.0)
    seasonality_file: Path = Path("data/istac_turistas_fuerteventura.csv")


class SimulationConfig(Frozen):
    """Episode clock.

    The episode starts ``warmup_days`` before ``start_day_of_year``; metrics and
    costs ignore the warm-up.
    """

    horizon_days: int = Field(default=364, ge=2)
    warmup_days: int = Field(default=56, ge=0)
    start_day_of_year: int = Field(default=0, ge=0, lt=365)
    start_weekday: int = Field(default=0, ge=0, lt=7)
    initial_cover_days: float = Field(default=7.0, ge=0.0)


class TuningConfig(Frozen):
    """Coordinate search for tunable policies, on seeds disjoint from evaluation seeds."""

    seeds: int = Field(default=20, ge=1)
    rounds: int = Field(default=4, ge=1)
    candidates_per_coordinate: int = Field(default=9, ge=3)


class ExperimentConfig(Frozen):
    """Grid of chains x demand processes x reliability scales x policies."""

    chains: tuple[ChainKind, ...] = (ChainKind.DOUBLE_INSULAR, ChainKind.CONTROL)
    demands: tuple[DemandKind, ...] = (DemandKind.SEASONAL, DemandKind.FLAT)
    reliability_scales: tuple[float, ...] = (1.0,)
    policies: tuple[str, ...] = ("base_stock",)
    evaluation_seeds: int = Field(default=20, ge=1)
    llm_evaluation_seeds: int = Field(default=5, ge=1)
    tuning: TuningConfig = TuningConfig()
    max_order_units: int = Field(default=400, ge=1)


class LLMConfig(Frozen):
    """Chat model behind the LLM policies.

    Attributes
    ----------
    backend
        ``stub`` is a deterministic offline policy for tests and smoke runs;
        ``openai_compatible`` calls ``base_url`` (Ollama by default).
    runtime_version
        Version string of the serving runtime; part of the replay-cache key.
    cache_mode
        ``replay`` never calls the model and fails on a miss; ``record`` calls it
        on a miss and stores the reply; ``off`` disables the cache.
    api_key_env
        Name of an environment variable holding a bearer token, if the endpoint needs one.
    """

    backend: Literal["stub", "openai_compatible"] = "stub"
    model: str = "hf.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF:Q4_K_M"
    base_url: str = "http://localhost:11434/v1"
    runtime_version: str = "ollama-0.40.22"
    temperature: float = Field(default=0.0, ge=0.0, le=2.0)
    sampling_seed: int = Field(default=0, ge=0)
    max_tokens: int = Field(default=48, ge=8)
    timeout_seconds: float = Field(default=120.0, gt=0.0)
    cache_mode: Literal["replay", "record", "off"] = "off"
    cache_path: Path | None = None
    api_key_env: str | None = None
    history_days: int = Field(default=7, ge=1, le=28)

    @model_validator(mode="after")
    def _cache_needs_path(self) -> "LLMConfig":
        if self.cache_mode != "off" and self.cache_path is None:
            raise ValueError("cache_path is required when cache_mode is not 'off'")
        return self


class RunConfig(Frozen):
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

    name: str = Field(min_length=1, pattern=r"^[A-Za-z0-9_.-]+$")
    seed: int = Field(ge=0, lt=2**32)
    output_dir: Path
    chain: ChainConfig
    routes: RoutesConfig = RoutesConfig()
    costs: CostsConfig = CostsConfig()
    demand: DemandConfig = DemandConfig()
    simulation: SimulationConfig = SimulationConfig()
    experiment: ExperimentConfig = ExperimentConfig()
    llm: LLMConfig = LLMConfig()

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
