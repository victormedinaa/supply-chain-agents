"""One LLM agent per stage, behind the :class:`~bullwhip_bench.policies.protocol.Policy` protocol.

Each stage gets its own prompt every day and must answer ``{"order": N}``. A
reply that is not valid JSON of that shape, or whose order falls outside
``[0, max_order]``, is replaced by the fallback policy's order for that stage
and counted. Episodes in a batch are decided one by one.
"""

from collections import deque
from dataclasses import dataclass

import numpy as np
from pydantic import BaseModel, ConfigDict, ValidationError

from bullwhip_bench.chain import Role
from bullwhip_bench.config import LLMConfig
from bullwhip_bench.llm.chat import ChatModel, ChatRequest
from bullwhip_bench.llm.prompt import (
    ORDER_SCHEMA,
    TEMPLATE_VERSION,
    WEEKDAY_NAMES,
    StageBrief,
    StageState,
    render_system,
    render_user,
)
from bullwhip_bench.policies.classical import FloatArray, InformationRegime
from bullwhip_bench.policies.protocol import DAYS_PER_WEEK, IntArray, Policy, PolicyContext
from bullwhip_bench.simulation import Observation

MAINLAND_SUPPLIER = "a mainland supplier in Andalusia"


class OrderReply(BaseModel):
    """The only reply shape accepted from the model."""

    model_config = ConfigDict(extra="forbid", strict=True)

    order: int


@dataclass(frozen=True)
class Geography:
    """Island names used in the prompts."""

    hub_island: str
    retail_island: str


@dataclass(frozen=True)
class AgentSetup:
    """Static settings of the LLM agents.

    Attributes
    ----------
    settings
        Model id, sampling parameters and history length.
    regime
        ``SHARED_POS`` adds the retailer's recent customer demand to every prompt.
    start_weekday
        Weekday of day 0, Monday = 0.
    """

    settings: LLMConfig
    regime: InformationRegime
    geography: Geography
    start_weekday: int


@dataclass
class LLMUsage:
    """Counters per episode, shape (E,), accumulated over a batch; latency is a sum."""

    decisions: IntArray
    fallbacks: IntArray
    prompt_tokens: IntArray
    completion_tokens: IntArray
    latency_seconds: FloatArray

    @classmethod
    def zeros(cls, n_episodes: int) -> "LLMUsage":
        """Empty counters for ``n_episodes`` episodes."""
        return cls(
            decisions=np.zeros(n_episodes, dtype=np.int64),
            fallbacks=np.zeros(n_episodes, dtype=np.int64),
            prompt_tokens=np.zeros(n_episodes, dtype=np.int64),
            completion_tokens=np.zeros(n_episodes, dtype=np.int64),
            latency_seconds=np.zeros(n_episodes, dtype=np.float64),
        )


class LLMPolicy:
    """Daily order per stage chosen by a chat model, with a validated fallback.

    Parameters
    ----------
    chat
        Model to query; usually a :class:`~bullwhip_bench.llm.replay.CachedChat`.
    fallback
        Policy whose order replaces an invalid reply, typically tuned base-stock.
    """

    def __init__(
        self,
        context: PolicyContext,
        chat: ChatModel,
        setup: AgentSetup,
        fallback: Policy,
    ) -> None:
        self.context = context
        self.chat = chat
        self.settings = setup.settings
        self.regime = setup.regime
        self.start_weekday = setup.start_weekday
        self.fallback = fallback
        stages = range(context.chain.n_stages)
        self.briefs = [_brief(context, setup.geography, stage) for stage in stages]
        self.usage = LLMUsage.zeros(0)
        self.history: deque[IntArray] = deque(maxlen=self.settings.history_days)
        self.pos_history: deque[IntArray] = deque(maxlen=self.settings.history_days)

    def reset(self, n_episodes: int) -> None:
        """Clear histories and counters, and reset the fallback."""
        self.fallback.reset(n_episodes)
        self.usage = LLMUsage.zeros(n_episodes)
        self.history.clear()
        self.pos_history.clear()

    def decide(self, observation: Observation) -> IntArray:
        """Ask the model once per episode and stage."""
        self.history.append(observation.incoming.copy())
        self.pos_history.append(observation.pos_demand.copy())
        fallback_orders = self.fallback.decide(observation)
        orders = fallback_orders.copy()
        for episode in range(orders.shape[0]):
            for stage in range(orders.shape[1]):
                order = self._ask(observation, episode, stage)
                self.usage.decisions[episode] += 1
                if order is None:
                    self.usage.fallbacks[episode] += 1
                else:
                    orders[episode, stage] = order
        return orders

    def _ask(self, observation: Observation, episode: int, stage: int) -> int | None:
        brief = self.briefs[stage]
        reply = self.chat.complete(
            ChatRequest(
                template_version=TEMPLATE_VERSION,
                model=self.settings.model,
                system=render_system(brief),
                user=render_user(brief, self._state(observation, episode, stage)),
                temperature=self.settings.temperature,
                seed=self.settings.sampling_seed,
                max_tokens=self.settings.max_tokens,
                json_schema=ORDER_SCHEMA,
            )
        )
        self.usage.prompt_tokens[episode] += reply.prompt_tokens
        self.usage.completion_tokens[episode] += reply.completion_tokens
        self.usage.latency_seconds[episode] += reply.latency_seconds
        return parse_order(reply.text, self.context.max_order)

    def _state(self, observation: Observation, episode: int, stage: int) -> StageState:
        shared = self.regime is InformationRegime.SHARED_POS
        return StageState(
            day=observation.day,
            weekday=(self.start_weekday + observation.day) % DAYS_PER_WEEK,
            on_hand=int(observation.on_hand[episode, stage]),
            backlog=int(observation.backlog[episode, stage]),
            on_order=int(observation.on_order[episode, stage]),
            incoming=int(observation.incoming[episode, stage]),
            history=tuple(int(day[episode, stage]) for day in self.history),
            pos_history=tuple(int(day[episode]) for day in self.pos_history) if shared else None,
        )


def parse_order(text: str, max_order: int) -> int | None:
    """The order in a reply, or None if the reply is malformed or out of bounds."""
    try:
        order = OrderReply.model_validate_json(text).order
    except ValidationError:
        return None
    return order if 0 <= order <= max_order else None


def _stage_name(role: Role, geography: Geography, retail_island: str) -> str:
    if role is Role.HUB:
        return f"the port hub on {geography.hub_island}"
    return f"the {role.value} on {retail_island}"


def _brief(context: PolicyContext, geography: Geography, stage: int) -> StageBrief:
    chain = context.chain
    retail_island = (
        geography.retail_island if Role.DISTRIBUTOR in chain.roles else geography.hub_island
    )
    upstream = stage + 1
    supplier = (
        _stage_name(chain.roles[upstream], geography, retail_island)
        if upstream < chain.n_stages
        else MAINLAND_SUPPLIER
    )
    route = chain.links[stage].config
    return StageBrief(
        stage=_stage_name(chain.roles[stage], geography, retail_island),
        supplier=supplier,
        retail_island=retail_island,
        holding=float(chain.holding[stage]),
        backorder=float(chain.backorder[stage]),
        fixed_order=float(chain.fixed_order[stage]),
        max_order=context.max_order,
        sailing_days=", ".join(WEEKDAY_NAMES[day] for day in sorted(route.sailing_weekdays)),
        transit=route.transit_days,
        order_delay=route.order_delay_days,
        mean_demand=context.mean_demand,
    )
