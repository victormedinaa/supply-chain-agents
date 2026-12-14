"""The contract every ordering policy honours, and what it may know about the chain."""

from dataclasses import dataclass
from typing import Protocol

import numpy as np
import numpy.typing as npt

from bullwhip_bench.chain import ChainSpec
from bullwhip_bench.simulation import Observation

IntArray = npt.NDArray[np.int64]
FloatArray = npt.NDArray[np.float64]
DAYS_PER_WEEK = 7


class Policy(Protocol):
    """Decides every stage's order at the end of each day, for a batch of episodes."""

    def reset(self, n_episodes: int) -> None:
        """Clear internal state before a new batch of ``n_episodes`` episodes."""
        ...

    def decide(self, observation: Observation) -> IntArray:
        """Non-negative integer orders, shape (E, n), at most the context's ``max_order``."""
        ...


@dataclass(frozen=True)
class PolicyContext:
    """Static knowledge shared by all policies.

    Attributes
    ----------
    chain
        Stages, legs and costs.
    mean_demand
        Long-run mean daily customer demand, in units.
    max_order
        Upper bound on any single daily order, in units.
    seed
        Seed for policies that randomise.
    """

    chain: ChainSpec
    mean_demand: float
    max_order: int
    seed: int

    def review_gap_days(self, stage: int) -> int:
        """Longest wait in days between consecutive sailings of the stage's inbound leg."""
        weekdays = sorted(self.chain.links[stage].config.sailing_weekdays)
        following = [*weekdays[1:], weekdays[0] + DAYS_PER_WEEK]
        return max(nxt - day for day, nxt in zip(weekdays, following, strict=True))

    def protection_days(self) -> FloatArray:
        """Lead time plus review gap per stage, shape (n,), a starting point for levels."""
        return np.array(
            [
                self.chain.lead_time_days(stage) + self.review_gap_days(stage)
                for stage in range(self.chain.n_stages)
            ],
            dtype=np.float64,
        )
