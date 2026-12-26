"""Declarative broker order-parameter wire translation table (plan 0032 / gap 0010)."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from tantra.adapters.errors import UnsupportedOrderParameter

__all__ = ["OrderWireMap"]


@dataclass(frozen=True, slots=True)
class OrderWireMap:
    """Declarative broker order-parameter wire translation table."""

    broker: str
    order_types: Mapping[Any, str]
    products: Mapping[Any, str]
    time_in_force: Mapping[Any, str]
    exchanges: Mapping[str, str] = field(default_factory=dict)
    sides: Mapping[Any, str] = field(default_factory=dict)
    statuses: Mapping[str, Any] = field(default_factory=dict)

    def map_order_type(self, order_type: Any) -> str:
        """Translate a canonical order type to the broker wire string."""
        mapped = self.order_types.get(order_type)
        if mapped is None:
            raise UnsupportedOrderParameter(self.broker, "order_type", order_type)
        return mapped

    def map_product(self, product_type: Any) -> str:
        """Translate a canonical product type to the broker wire string."""
        mapped = self.products.get(product_type)
        if mapped is None:
            raise UnsupportedOrderParameter(self.broker, "product_type", product_type)
        return mapped

    def map_tif(self, tif: Any) -> str:
        """Translate a canonical time-in-force to the broker wire string."""
        mapped = self.time_in_force.get(tif)
        if mapped is None:
            raise UnsupportedOrderParameter(self.broker, "time_in_force", tif)
        return mapped

    def map_exchange(self, exchange: str) -> str:
        """Translate a canonical exchange code to the broker wire string."""
        key = exchange.strip().upper()
        mapped = self.exchanges.get(key)
        if mapped is None:
            raise UnsupportedOrderParameter(self.broker, "exchange", exchange)
        return mapped

    def map_side(self, side: Any) -> str:
        """Translate a canonical order side to the broker wire string."""
        mapped = self.sides.get(side)
        if mapped is None:
            raise UnsupportedOrderParameter(self.broker, "side", side)
        return mapped

    def map_status(self, status: str) -> Any:
        """Translate a broker wire order status string to the canonical status."""
        key = status.strip().upper()
        mapped = self.statuses.get(key)
        if mapped is None:
            raise UnsupportedOrderParameter(self.broker, "status", status)
        return mapped
