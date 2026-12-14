"""Named policies and policies loaded from an import path ``module:Class``.

A registry entry builds a policy from the context and a parameter array of
shape (E, d). Tunable entries also give a starting point of shape (d,) for
:func:`bullwhip_bench.tuning.tune`; untuned entries have ``d = 0``.
"""

import importlib
import importlib.util
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType

import numpy as np

from bullwhip_bench.policies.classical import (
    BaseStock,
    FloatArray,
    ForecastOrderUpTo,
    InformationRegime,
    PeriodicBaseStock,
    RandomWithinBounds,
    ReorderPointOrderUpTo,
    StermanHeuristic,
)
from bullwhip_bench.policies.protocol import Policy, PolicyContext

INITIAL_ORDER_QUANTITY_DAYS = 1.0
SAFETY_DAYS = 1.0

PolicyBuilder = Callable[[PolicyContext, FloatArray], Policy]
StartingPoint = Callable[[PolicyContext], FloatArray]


class UnknownPolicyError(LookupError):
    """Raised when a policy name is neither registered nor an importable ``module:Class``."""


@dataclass(frozen=True)
class PolicySpec:
    """How to build one policy and, if tunable, where its tuning starts."""

    name: str
    summary: str
    build: PolicyBuilder
    starting_point: StartingPoint | None = None

    @property
    def tunable(self) -> bool:
        """Whether :func:`bullwhip_bench.tuning.tune` searches its parameters."""
        return self.starting_point is not None


def _cover_start(context: PolicyContext) -> FloatArray:
    return context.protection_days() + SAFETY_DAYS


def _level_start(context: PolicyContext) -> FloatArray:
    return context.mean_demand * _cover_start(context)


def _reorder_start(context: PolicyContext) -> FloatArray:
    quantities = np.full(context.chain.n_stages, INITIAL_ORDER_QUANTITY_DAYS * context.mean_demand)
    return np.concatenate([_level_start(context), quantities])


def _build_reorder(context: PolicyContext, params: FloatArray) -> Policy:
    n = context.chain.n_stages
    return ReorderPointOrderUpTo(context, params[:, :n], params[:, n:])


def _forecast_builder(regime: InformationRegime) -> PolicyBuilder:
    def build(context: PolicyContext, params: FloatArray) -> Policy:
        return ForecastOrderUpTo(context, params, regime)

    return build


REGISTRY: dict[str, PolicySpec] = {
    spec.name: spec
    for spec in (
        PolicySpec(
            "base_stock",
            "order up to a tuned inventory-position level per stage",
            BaseStock,
            _level_start,
        ),
        PolicySpec(
            "periodic_base_stock",
            "base-stock that orders only when the order meets a sailing upstream",
            PeriodicBaseStock,
            _level_start,
        ),
        PolicySpec(
            "s_S",
            "(s, S): below a tuned reorder point, order up to a tuned level",
            _build_reorder,
            _reorder_start,
        ),
        PolicySpec(
            "sterman",
            "Sterman (1989) anchoring and adjustment, untuned",
            lambda context, _: StermanHeuristic(context),
        ),
        PolicySpec(
            "ma_order_up_to",
            "order up to tuned days of a 14-day moving average of incoming orders",
            _forecast_builder(InformationRegime.LOCAL),
            _cover_start,
        ),
        PolicySpec(
            "shared_pos_order_up_to",
            "as ma_order_up_to, but every stage forecasts from retail demand",
            _forecast_builder(InformationRegime.SHARED_POS),
            _cover_start,
        ),
        PolicySpec(
            "random",
            "uniform orders between 0 and twice the mean demand, a floor",
            lambda context, _: RandomWithinBounds(context),
        ),
    )
}


def resolve_policy(name: str) -> PolicySpec:
    """Registered policy ``name``, or an external class given as ``module:Class``.

    The module part is either an importable dotted name or a path to a ``.py``
    file. An external class is called with the :class:`PolicyContext` and must
    provide ``reset`` and ``decide``; it is not tuned.

    Raises
    ------
    UnknownPolicyError
        If the name is not registered and cannot be imported as a policy class.
    """
    if name in REGISTRY:
        return REGISTRY[name]
    if ":" not in name:
        known = ", ".join(sorted(REGISTRY))
        raise UnknownPolicyError(f"unknown policy {name!r}; registered: {known}")
    module_name, _, attribute = name.rpartition(":")
    try:
        policy_class = getattr(_load_module(module_name), attribute)
    except (ImportError, AttributeError, OSError) as error:
        raise UnknownPolicyError(f"cannot import policy {name!r}: {error}") from error
    if not all(callable(getattr(policy_class, method, None)) for method in ("reset", "decide")):
        raise UnknownPolicyError(f"{name!r} does not define reset and decide")
    return PolicySpec(name, f"external policy {name}", lambda context, _: policy_class(context))


def _load_module(module_name: str) -> ModuleType:
    if not module_name.endswith(".py"):
        return importlib.import_module(module_name)
    path = Path(module_name)
    spec = importlib.util.spec_from_file_location(path.stem, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module
