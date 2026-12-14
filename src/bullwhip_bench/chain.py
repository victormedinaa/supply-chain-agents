"""Topology of the double-insular chain and of its single-insular control.

Stages are indexed from downstream to upstream: stage 0 is the retailer and
the last stage orders from the mainland supplier, an unlimited source. Link
``j`` carries goods from stage ``j + 1`` (or the supplier) into stage ``j``.
"""

from dataclasses import dataclass
from enum import StrEnum

import numpy as np
import numpy.typing as npt

from bullwhip_bench.config import ChainKind, CostsConfig, EchelonCost, RouteConfig, RoutesConfig
from bullwhip_bench.sailings import scale_reliability
from bullwhip_bench.seeding import Stream

FloatArray = npt.NDArray[np.float64]


class Role(StrEnum):
    """Stocking stage of the chain."""

    RETAILER = "retailer"
    DISTRIBUTOR = "distributor"
    HUB = "hub"


class Route(StrEnum):
    """Transport leg; each has its own random stream shared across chains."""

    MAINLAND = "mainland"
    INTER_ISLAND = "inter_island"
    LOCAL_TRUCK = "local_truck"
    LAND_TRUNK = "land_trunk"

    @property
    def stream(self) -> Stream:
        """Random stream of this leg's sailing draws."""
        return _ROUTE_STREAMS[self]


_ROUTE_STREAMS = {
    Route.MAINLAND: Stream.MAINLAND,
    Route.INTER_ISLAND: Stream.INTER_ISLAND,
    Route.LOCAL_TRUCK: Stream.LOCAL_TRUCK,
    Route.LAND_TRUNK: Stream.LAND_TRUNK,
}

_TOPOLOGY: dict[ChainKind, tuple[tuple[Role, Route], ...]] = {
    ChainKind.DOUBLE_INSULAR: (
        (Role.RETAILER, Route.LOCAL_TRUCK),
        (Role.DISTRIBUTOR, Route.INTER_ISLAND),
        (Role.HUB, Route.MAINLAND),
    ),
    ChainKind.CONTROL: (
        (Role.RETAILER, Route.LOCAL_TRUCK),
        (Role.HUB, Route.MAINLAND),
    ),
    ChainKind.LAND_CONTROL: (
        (Role.RETAILER, Route.LOCAL_TRUCK),
        (Role.DISTRIBUTOR, Route.LAND_TRUNK),
        (Role.HUB, Route.MAINLAND),
    ),
}


@dataclass(frozen=True)
class Link:
    """Inbound leg of one stage."""

    route: Route
    config: RouteConfig


@dataclass(frozen=True)
class ChainSpec:
    """Stages, their inbound legs and their costs, downstream first.

    Cost arrays have shape (n_stages,).
    """

    roles: tuple[Role, ...]
    links: tuple[Link, ...]
    holding: FloatArray
    backorder: FloatArray
    fixed_order: FloatArray

    @property
    def crosses_islands(self) -> bool:
        """Whether goods take an inter-island sailing before reaching the retailer."""
        return any(link.route is Route.INTER_ISLAND for link in self.links)

    @property
    def n_stages(self) -> int:
        """Number of stocking stages."""
        return len(self.roles)

    def lead_time_days(self, stage: int) -> int:
        """Order delay plus on-time transit of the stage's inbound leg, in days."""
        config = self.links[stage].config
        return config.order_delay_days + config.transit_days


def build_chain(
    kind: ChainKind, routes: RoutesConfig, costs: CostsConfig, reliability_scale: float
) -> ChainSpec:
    """Chain of the given kind with sailing unreliability multiplied by ``reliability_scale``."""
    stages = _TOPOLOGY[kind]
    links = tuple(
        Link(route, scale_reliability(getattr(routes, route.value), reliability_scale))
        for _, route in stages
    )
    stage_costs: list[EchelonCost] = [getattr(costs, role.value) for role, _ in stages]
    return ChainSpec(
        roles=tuple(role for role, _ in stages),
        links=links,
        holding=np.array([cost.holding for cost in stage_costs]),
        backorder=np.array([cost.backorder for cost in stage_costs]),
        fixed_order=np.array([cost.fixed_order for cost in stage_costs]),
    )
