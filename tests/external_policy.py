import numpy as np

from bullwhip_bench.policies.protocol import IntArray, PolicyContext
from bullwhip_bench.simulation import Observation


class OrderWhatArrives:
    def __init__(self, context: PolicyContext) -> None:
        self.context = context

    def reset(self, n_episodes: int) -> None:
        pass

    def decide(self, observation: Observation) -> IntArray:
        return np.asarray(observation.incoming, dtype=np.int64)


class NotAPolicy:
    pass
