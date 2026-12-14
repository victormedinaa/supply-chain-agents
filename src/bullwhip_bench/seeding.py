"""Independent random streams per episode, purpose and source of randomness.

Each stream is a ``numpy`` generator seeded from the tuple
``(root_seed, purpose, episode_index, stream)``. Two chains simulated with the
same key therefore see identical demand and identical mainland sailing draws,
and tuning episodes never share a stream with evaluation episodes.
"""

from dataclasses import dataclass
from enum import IntEnum

import numpy as np


class Purpose(IntEnum):
    """Why an episode is simulated; keeps tuning and evaluation seeds disjoint."""

    TUNING = 1
    EVALUATION = 2


class Stream(IntEnum):
    """Source of randomness inside one episode."""

    DEMAND = 1
    MAINLAND = 2
    INTER_ISLAND = 3
    LOCAL_TRUCK = 4
    LAND_TRUNK = 5


@dataclass(frozen=True)
class EpisodeKey:
    """Identity of one simulated episode."""

    root_seed: int
    purpose: Purpose
    index: int

    def rng(self, stream: Stream) -> np.random.Generator:
        """Generator for one stream of this episode."""
        entropy = [self.root_seed, int(self.purpose), self.index, int(stream)]
        return np.random.default_rng(np.random.SeedSequence(entropy))


def episode_keys(root_seed: int, purpose: Purpose, count: int) -> tuple[EpisodeKey, ...]:
    """The first ``count`` episode keys for a purpose."""
    return tuple(EpisodeKey(root_seed, purpose, index) for index in range(count))
