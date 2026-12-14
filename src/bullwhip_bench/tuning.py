"""Simulation-based tuning of policy parameters by batched coordinate search.

For each coordinate in turn, ``candidates_per_coordinate`` values spread over
``current +/- step`` are evaluated together: every candidate runs on the same
tuning episodes (common random numbers) inside one numpy batch, and the one
with the lowest mean total cost is kept. Steps halve after each round, down to
one unit. Parameters are non-negative and rounded to integers.
"""

from dataclasses import dataclass

import numpy as np

from bullwhip_bench.config import TuningConfig
from bullwhip_bench.policies.classical import FloatArray
from bullwhip_bench.policies.registry import PolicySpec
from bullwhip_bench.rollout import Bench

MIN_STEP = 1.0


@dataclass(frozen=True)
class TuningResult:
    """Best parameters found and the budget spent.

    Attributes
    ----------
    parameters
        Shape (d,).
    mean_cost
        Mean total cost of ``parameters`` over the tuning episodes.
    episodes_simulated
        Candidate evaluations times tuning episodes.
    """

    parameters: FloatArray
    mean_cost: float
    episodes_simulated: int


def mean_costs(spec: PolicySpec, bench: Bench, candidates: FloatArray) -> FloatArray:
    """Mean total cost of each candidate row over the bench's episodes, shape (k,)."""
    n_candidates, n_episodes = len(candidates), bench.scenario.n_episodes
    policy = spec.build(bench.context, np.repeat(candidates, n_episodes, axis=0))
    _, metrics = bench.repeat(n_candidates).simulate(policy)
    return np.asarray(metrics.total_cost.reshape(n_candidates, n_episodes).mean(axis=1))


def tune(spec: PolicySpec, bench: Bench, config: TuningConfig) -> TuningResult:
    """Coordinate search from ``spec.starting_point`` on the bench's tuning episodes.

    Raises
    ------
    ValueError
        If the policy is not tunable.
    """
    if spec.starting_point is None:
        raise ValueError(f"policy {spec.name} has no tunable parameters")
    best = np.rint(spec.starting_point(bench.context))
    steps = np.maximum(MIN_STEP, np.rint(best / 2))
    offsets = np.linspace(-1.0, 1.0, config.candidates_per_coordinate)
    evaluations = 0
    best_cost = float("inf")
    for _ in range(config.rounds):
        for coordinate in range(len(best)):
            candidates = np.tile(best, (config.candidates_per_coordinate, 1))
            values = np.maximum(0.0, np.rint(best[coordinate] + steps[coordinate] * offsets))
            candidates[:, coordinate] = values
            costs = mean_costs(spec, bench, candidates)
            evaluations += len(candidates)
            best, best_cost = candidates[int(np.argmin(costs))], float(costs.min())
        steps = np.maximum(MIN_STEP, np.rint(steps / 2))
    return TuningResult(best, best_cost, evaluations * bench.scenario.n_episodes)
