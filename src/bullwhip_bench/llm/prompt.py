"""Versioned prompt template for one stage's daily order.

Any edit to the template strings must bump ``TEMPLATE_VERSION`` and register
the new hash in ``TEMPLATE_HASHES``; a test enforces it, because the version is
part of the replay-cache key and stale cached replies would otherwise be served.
"""

import hashlib
from dataclasses import dataclass

TEMPLATE_VERSION = 1

SYSTEM_TEMPLATE = (
    "You manage the inventory of {stage} in a serial supply chain that ends at a retailer "
    "on {retail_island}. Each day you decide how many units to order from {supplier}. "
    "Costs: holding {holding} per unit per day, backorder {backorder} per unit per day, "
    "{fixed_order} per order placed. Reply only with JSON of the form "
    '{{"order": N}} where N is an integer between 0 and {max_order}.'
)

USER_TEMPLATE = (
    "Day {day} ({weekday}). On hand: {on_hand}. Backlog: {backlog}. "
    "On order, not yet received: {on_order}. Inventory position: {position}. "
    "Demand you received today: {incoming}. "
    "Demand you received over the last {history_days} days, oldest first: {history}. "
    "{shared_line}"
    "Goods from your supplier sail on {sailing_days} and arrive {transit} day(s) after "
    "sailing; your orders reach the supplier {order_delay} day(s) after you place them. "
    "Mean daily retail demand is about {mean_demand} units. "
    "How many units do you order today?"
)

SHARED_LINE_TEMPLATE = (
    "Retail customer demand over the last {history_days} days, oldest first: {pos_history}. "
)

TEMPLATE_HASHES = {1: "af248c01b5fa3548eddcc45dcf1c958148f7ed22ff0f6edeaa4d2bf548cb6bc6"}

ORDER_SCHEMA: dict[str, object] = {
    "type": "object",
    "properties": {"order": {"type": "integer"}},
    "required": ["order"],
    "additionalProperties": False,
}

WEEKDAY_NAMES = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")


def template_hash() -> str:
    """SHA-256 of the three template strings."""
    material = "\x1f".join((SYSTEM_TEMPLATE, USER_TEMPLATE, SHARED_LINE_TEMPLATE))
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class StageBrief:
    """Fixed facts about one stage, rendered into the system prompt and the logistics line."""

    stage: str
    supplier: str
    retail_island: str
    holding: float
    backorder: float
    fixed_order: float
    max_order: int
    sailing_days: str
    transit: int
    order_delay: int
    mean_demand: float


@dataclass(frozen=True)
class StageState:
    """What the stage sees today."""

    day: int
    weekday: int
    on_hand: int
    backlog: int
    on_order: int
    incoming: int
    history: tuple[int, ...]
    pos_history: tuple[int, ...] | None


def render_system(brief: StageBrief) -> str:
    """System prompt of one stage."""
    return SYSTEM_TEMPLATE.format(
        stage=brief.stage,
        retail_island=brief.retail_island,
        supplier=brief.supplier,
        holding=brief.holding,
        backorder=brief.backorder,
        fixed_order=brief.fixed_order,
        max_order=brief.max_order,
    )


def render_user(brief: StageBrief, state: StageState) -> str:
    """User prompt of one stage on one day."""
    shared_line = ""
    if state.pos_history is not None:
        shared_line = SHARED_LINE_TEMPLATE.format(
            history_days=len(state.pos_history), pos_history=_listed(state.pos_history)
        )
    return USER_TEMPLATE.format(
        day=state.day,
        weekday=WEEKDAY_NAMES[state.weekday],
        on_hand=state.on_hand,
        backlog=state.backlog,
        on_order=state.on_order,
        position=state.on_hand - state.backlog + state.on_order,
        incoming=state.incoming,
        history_days=len(state.history),
        history=_listed(state.history),
        shared_line=shared_line,
        sailing_days=brief.sailing_days,
        transit=brief.transit,
        order_delay=brief.order_delay,
        mean_demand=round(brief.mean_demand),
    )


def _listed(values: tuple[int, ...]) -> str:
    return ", ".join(str(value) for value in values)
