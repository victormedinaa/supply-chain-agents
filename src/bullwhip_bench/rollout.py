"""Run a policy through a batch of episodes."""

from dataclasses import dataclass

import numpy as np

from bullwhip_bench.metrics import BatchMetrics, compute_metrics
from bullwhip_bench.policies.protocol import IntArray, Policy, PolicyContext
from bullwhip_bench.scenario import Scenario
from bullwhip_bench.simulation import SerialChainEnv, Trajectory


def initial_on_hand(context: PolicyContext, cover_days: float) -> IntArray:
    """Starting stock per stage: ``cover_days`` of mean demand, shape (n,)."""
    units = round(cover_days * context.mean_demand)
    return np.full(context.chain.n_stages, units, dtype=np.int64)


def rollout(env: SerialChainEnv, policy: Policy) -> Trajectory:
    """Reset the environment and the policy, then step until the horizon."""
    observation, _ = env.reset()
    policy.reset(env.scenario.n_episodes)
    truncated = False
    while not truncated:
        observation, _, _, truncated, _ = env.step(policy.decide(observation))
    return env.trajectory


@dataclass(frozen=True)
class Bench:
    """A chain, a batch of episodes and the measurement window to run policies on."""

    context: PolicyContext
    scenario: Scenario
    start: IntArray
    warmup_days: int

    def repeat(self, times: int) -> "Bench":
        """The same bench with its episodes tiled ``times`` times."""
        return Bench(self.context, self.scenario.repeat(times), self.start, self.warmup_days)

    def first(self, count: int) -> "Bench":
        """The same bench restricted to its first ``count`` episodes."""
        return Bench(self.context, self.scenario.first(count), self.start, self.warmup_days)

    def simulate(self, policy: Policy) -> tuple[Trajectory, BatchMetrics]:
        """Roll ``policy`` out on every episode and compute its metrics."""
        env = SerialChainEnv(self.context.chain, self.scenario, self.start)
        trajectory = rollout(env, policy)
        return trajectory, compute_metrics(trajectory, self.warmup_days)
