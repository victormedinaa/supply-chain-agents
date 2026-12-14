"""Grid of chains x demand processes x reliability scales x policies.

Per cell, tunable policies are tuned on ``Purpose.TUNING`` episodes and then
evaluated, with every other policy, on the same ``Purpose.EVALUATION``
episodes. LLM policies run on the first ``llm_evaluation_seeds`` of those
episodes, with tuned periodic base-stock as their fallback.
"""

import itertools
import json
import logging
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from bullwhip_bench.chain import ChainSpec, Role, build_chain
from bullwhip_bench.config import ChainKind, DemandKind, RunConfig
from bullwhip_bench.demand import DAYS_PER_YEAR, daily_means, monthly_index, read_monthly_series
from bullwhip_bench.llm.chat import ChatModel
from bullwhip_bench.metrics import BatchMetrics
from bullwhip_bench.policies.classical import InformationRegime
from bullwhip_bench.policies.llm import AgentSetup, Geography, LLMPolicy, LLMUsage
from bullwhip_bench.policies.protocol import Policy, PolicyContext
from bullwhip_bench.policies.registry import REGISTRY, resolve_policy
from bullwhip_bench.rollout import Bench, initial_on_hand
from bullwhip_bench.scenario import draw_scenario
from bullwhip_bench.seeding import Purpose, episode_keys
from bullwhip_bench.simulation import Trajectory
from bullwhip_bench.tuning import TuningResult, tune

logger = logging.getLogger(__name__)

LLM_POLICIES = {
    "llm_local": InformationRegime.LOCAL,
    "llm_shared_pos": InformationRegime.SHARED_POS,
}
FALLBACK_POLICY = "periodic_base_stock"
TRAJECTORY_DEMAND = DemandKind.SEASONAL
TRAJECTORY_RELIABILITY = 1.0


@dataclass(frozen=True)
class Cell:
    """One combination of chain, demand process and reliability scale."""

    chain: ChainKind
    demand: DemandKind
    reliability: float

    def labels(self) -> dict[str, object]:
        """Column values identifying the cell in every output table."""
        return {
            "chain": self.chain.value,
            "demand": self.demand.value,
            "reliability_scale": self.reliability,
        }


@dataclass(frozen=True)
class ExperimentTables:
    """Tidy outputs: one row per episode, per tuned policy, and per stage-day."""

    episodes: pd.DataFrame
    tuning: pd.DataFrame
    trajectories: pd.DataFrame


def cells(config: RunConfig) -> Iterator[Cell]:
    """Every cell of the configured grid, in a fixed order."""
    grid = config.experiment
    for chain, demand, scale in itertools.product(
        grid.chains, grid.demands, grid.reliability_scales
    ):
        yield Cell(chain, demand, scale)


def run_experiment(config: RunConfig, chat: ChatModel) -> ExperimentTables:
    """Run the whole grid and collect its tables."""
    index = monthly_index(read_monthly_series(config.demand.seasonality_file))
    episodes: list[dict[str, object]] = []
    tuning: list[dict[str, object]] = []
    trajectories: list[pd.DataFrame] = []
    for cell in cells(config):
        logger.info("cell %s", cell.labels())
        runner = CellRunner(config, cell, index, chat)
        cell_episodes, cell_tuning, cell_trajectories = runner.run()
        episodes += cell_episodes
        tuning += cell_tuning
        trajectories += cell_trajectories
    return ExperimentTables(
        episodes=pd.DataFrame(episodes),
        tuning=pd.DataFrame(tuning),
        trajectories=pd.concat(trajectories, ignore_index=True)
        if trajectories
        else pd.DataFrame(),
    )


class CellRunner:
    """Tunes and evaluates every configured policy in one cell."""

    def __init__(self, config: RunConfig, cell: Cell, index: np.ndarray, chat: ChatModel) -> None:
        self.config = config
        self.cell = cell
        self.chat = chat
        self.context = _policy_context(config, cell)
        means = _cell_daily_means(config, cell, index)
        start = initial_on_hand(self.context, config.simulation.initial_cover_days)
        grid = config.experiment
        self.tuning_bench = self._bench(Purpose.TUNING, grid.tuning.seeds, means, start)
        self.evaluation_bench = self._bench(
            Purpose.EVALUATION, grid.evaluation_seeds, means, start
        )
        self.tuned: dict[str, TuningResult] = {}

    def _bench(self, purpose: Purpose, count: int, means: np.ndarray, start: np.ndarray) -> Bench:
        keys = episode_keys(self.config.seed, purpose, count)
        sim = self.config.simulation
        scenario = draw_scenario(self.context.chain, keys, means, sim.start_weekday)
        return Bench(self.context, scenario, start, sim.warmup_days)

    def run(self) -> tuple[list[dict[str, object]], list[dict[str, object]], list[pd.DataFrame]]:
        """Episode rows, tuning rows and trajectory frames of this cell."""
        episodes: list[dict[str, object]] = []
        trajectories: list[pd.DataFrame] = []
        for name in self.config.experiment.policies:
            policy, bench = self._policy(name)
            trajectory, metrics = bench.simulate(policy)
            usage = policy.usage if isinstance(policy, LLMPolicy) else None
            labels = {**self.cell.labels(), "policy": name}
            episodes += _episode_rows(labels, self.context.chain, metrics, usage)
            if self._records_trajectory():
                trajectories.append(_trajectory_frame(labels, self.context.chain, trajectory))
        tuning_rows = [
            {**self.cell.labels(), "policy": name, **_tuning_columns(result)}
            for name, result in self.tuned.items()
        ]
        return episodes, tuning_rows, trajectories

    def _policy(self, name: str) -> tuple[Policy, Bench]:
        if name in LLM_POLICIES:
            return self._llm_policy(LLM_POLICIES[name])
        spec = resolve_policy(name)
        n_episodes = self.evaluation_bench.scenario.n_episodes
        params = (
            np.tile(self._tuned(name).parameters, (n_episodes, 1))
            if spec.tunable
            else np.zeros((n_episodes, 0))
        )
        return spec.build(self.context, params), self.evaluation_bench

    def _tuned(self, name: str) -> TuningResult:
        if name not in self.tuned:
            result = tune(REGISTRY[name], self.tuning_bench, self.config.experiment.tuning)
            logger.info("tuned %s: %s", name, result.parameters.tolist())
            self.tuned[name] = result
        return self.tuned[name]

    def _llm_policy(self, regime: InformationRegime) -> tuple[Policy, Bench]:
        n_episodes = min(
            self.config.experiment.llm_evaluation_seeds, self.evaluation_bench.scenario.n_episodes
        )
        bench = self.evaluation_bench.first(n_episodes)
        levels = np.tile(self._tuned(FALLBACK_POLICY).parameters, (n_episodes, 1))
        fallback = REGISTRY[FALLBACK_POLICY].build(self.context, levels)
        setup = _agent_setup(self.config, regime)
        return LLMPolicy(self.context, self.chat, setup, fallback), bench

    def _records_trajectory(self) -> bool:
        return (
            self.cell.demand is TRAJECTORY_DEMAND
            and self.cell.reliability == TRAJECTORY_RELIABILITY
        )


def _policy_context(config: RunConfig, cell: Cell) -> PolicyContext:
    return PolicyContext(
        chain=build_chain(cell.chain, config.routes, config.costs, cell.reliability),
        mean_demand=config.demand.base_mean_per_day,
        max_order=config.experiment.max_order_units,
        seed=config.seed,
        start_weekday=config.simulation.start_weekday,
    )


def _cell_daily_means(config: RunConfig, cell: Cell, index: np.ndarray) -> np.ndarray:
    sim = config.simulation
    n_days = sim.warmup_days + sim.horizon_days
    first_day = (sim.start_day_of_year - sim.warmup_days) % DAYS_PER_YEAR
    return daily_means(cell.demand, index, config.demand.base_mean_per_day, first_day, n_days)


def _agent_setup(config: RunConfig, regime: InformationRegime) -> AgentSetup:
    return AgentSetup(
        settings=config.llm,
        regime=regime,
        geography=Geography(config.chain.hub_island.value, config.chain.destination_island.value),
        start_weekday=config.simulation.start_weekday,
    )


def _episode_rows(
    labels: dict[str, object], chain: ChainSpec, metrics: BatchMetrics, usage: LLMUsage | None
) -> list[dict[str, object]]:
    order_fees = metrics.orders_placed @ chain.fixed_order
    return [
        {
            **labels,
            "seed_index": episode,
            "total_cost": float(metrics.total_cost[episode]),
            "order_fees": float(order_fees[episode]),
            "fill_rate": float(metrics.fill_rate[episode]),
            "retailer_stockout_days": int(metrics.stockout_days[episode, 0]),
            **_stage_columns(chain.roles, metrics, episode),
            **_usage_columns(usage, episode),
        }
        for episode in range(len(metrics.total_cost))
    ]


def _stage_columns(
    roles: tuple[Role, ...], metrics: BatchMetrics, episode: int
) -> dict[str, object]:
    columns: dict[str, object] = {}
    for role in Role:
        present = role in roles
        stage = roles.index(role) if present else -1
        columns[f"bullwhip_{role.value}"] = (
            float(metrics.bullwhip[episode, stage]) if present else np.nan
        )
        columns[f"stockout_days_{role.value}"] = (
            int(metrics.stockout_days[episode, stage]) if present else np.nan
        )
    return columns


def _trajectory_frame(
    labels: dict[str, object], chain: ChainSpec, trajectory: Trajectory
) -> pd.DataFrame:
    frames = [
        pd.DataFrame(
            {
                **labels,
                "role": role.value,
                "day": np.arange(trajectory.demand.shape[1]),
                "retail_demand": trajectory.demand[0],
                "order": trajectory.orders[0, stage],
                "on_hand": trajectory.on_hand[0, stage],
                "backlog": trajectory.backlog[0, stage],
            }
        )
        for stage, role in enumerate(chain.roles)
    ]
    return pd.concat(frames, ignore_index=True)


def _usage_columns(usage: LLMUsage | None, episode: int) -> dict[str, object]:
    if usage is None:
        return {
            "decisions": np.nan,
            "fallbacks": np.nan,
            "prompt_tokens": np.nan,
            "completion_tokens": np.nan,
            "mean_latency_seconds": np.nan,
        }
    decisions = int(usage.decisions[episode])
    return {
        "decisions": decisions,
        "fallbacks": int(usage.fallbacks[episode]),
        "prompt_tokens": int(usage.prompt_tokens[episode]),
        "completion_tokens": int(usage.completion_tokens[episode]),
        "mean_latency_seconds": float(usage.latency_seconds[episode]) / max(1, decisions),
    }


def _tuning_columns(result: TuningResult) -> dict[str, object]:
    return {
        "parameters": json.dumps(result.parameters.tolist()),
        "tuning_mean_cost": result.mean_cost,
        "episodes_simulated": result.episodes_simulated,
    }


EPISODES_FILENAME = "episodes.csv"
TUNING_FILENAME = "tuning.csv"
TRAJECTORIES_FILENAME = "trajectories.csv.gz"


def write_tables(tables: ExperimentTables, run_dir: Path) -> None:
    """Write the three tables as CSV into ``run_dir``."""
    run_dir.mkdir(parents=True, exist_ok=True)
    tables.episodes.to_csv(run_dir / EPISODES_FILENAME, index=False)
    tables.tuning.to_csv(run_dir / TUNING_FILENAME, index=False)
    tables.trajectories.to_csv(
        run_dir / TRAJECTORIES_FILENAME,
        index=False,
        compression={"method": "gzip", "mtime": 0},
    )
