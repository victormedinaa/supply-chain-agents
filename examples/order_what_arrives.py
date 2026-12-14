"""An external policy: ``--policies examples/order_what_arrives.py:OrderWhatArrives``.

Every stage reorders exactly the demand it received today. This pass-through
rule passes customer demand up the chain unchanged, so the retailer's bullwhip
ratio is 1 by construction.
"""

import numpy as np

from bullwhip_bench.policies.protocol import IntArray, PolicyContext
from bullwhip_bench.simulation import Observation


class OrderWhatArrives:
    """Order today's incoming demand at every stage."""

    def __init__(self, context: PolicyContext) -> None:
        self.context = context

    def reset(self, n_episodes: int) -> None:
        """Stateless; nothing to clear."""

    def decide(self, observation: Observation) -> IntArray:
        """Today's incoming demand, capped at the context's order bound."""
        return np.minimum(observation.incoming, self.context.max_order)
