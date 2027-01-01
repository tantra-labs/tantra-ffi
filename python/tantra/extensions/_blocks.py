"""Artifact blocks and the advisory `OrderBasketProposal` (exact decimals)."""

from __future__ import annotations

import itertools
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Any, ClassVar, Literal

from tantra.extensions._errors import BlockError
from tantra.extensions._manifest import check_ext_id, check_key
from tantra.extensions._types import (
    Instrument,
    check_text,
    dec_str,
    is_dec_str,
    is_int_str,
    opt_text,
    parse_date,
    to_decimal,
    ts_wire,
)

E = BlockError
ColumnType = Literal["text", "decimal", "integer", "date", "instrument"]
MarkerShape = Literal["arrow_up", "arrow_down", "circle", "square"]
MetricFormat = Literal["decimal", "percent", "currency", "integer"]
Side = Literal["buy", "sell"]
_COLUMN_TYPES = ("text", "decimal", "integer", "date", "instrument")
_SHAPES = ("arrow_up", "arrow_down", "circle", "square")
_FORMATS = ("decimal", "percent", "currency", "integer")
_EQ_SUFFIXES = ("-EQ", "-BE", "-BZ", "-SM")


def _set(obj: object, name: str, value: object) -> None:
    object.__setattr__(obj, name, value)


@dataclass(frozen=True, slots=True)
class OrderType:
    """Core `OrderType` (adjacently tagged by `type`)."""

    type: Literal["market", "limit", "stop_loss", "stop_limit"]
    price: Decimal | None = None
    trigger: Decimal | None = None

    def __post_init__(self) -> None:
        if self.type == "market":
            if self.price is not None or self.trigger is not None:
                raise E("market order takes no price")
        elif self.type in ("limit", "stop_loss"):
            if self.trigger is not None:
                raise E(f"{self.type} takes no trigger")
            _set(self, "price", to_decimal("price", self.price, E))
        elif self.type == "stop_limit":
            _set(self, "price", to_decimal("limit price", self.price, E))
            _set(self, "trigger", to_decimal("trigger price", self.trigger, E))
        else:
            raise E(f"unknown order type {self.type!r}")

    @classmethod
    def market(cls) -> OrderType:
        """Market order."""
        return cls("market")

    @classmethod
    def limit(cls, price: Decimal | int) -> OrderType:
        """Limit order."""
        return cls("limit", price)  # type: ignore[arg-type]

    @classmethod
    def stop_loss(cls, price: Decimal | int) -> OrderType:
        """Stop-loss order at trigger price."""
        return cls("stop_loss", price)  # type: ignore[arg-type]

    @classmethod
    def stop_limit(cls, trigger: Decimal | int, limit: Decimal | int) -> OrderType:
        """Stop-limit order."""
        return cls("stop_limit", limit, trigger)  # type: ignore[arg-type]

    def to_wire(self) -> dict[str, Any]:
        """Core `OrderType` JSON shape."""
        if self.type == "market":
            return {"type": "market"}
        assert self.price is not None
        if self.type == "stop_limit":
            assert self.trigger is not None
            return {
                "type": "stop_limit",
                "price": {
                    "limit": dec_str(self.price),
                    "trigger": dec_str(self.trigger),
                },
            }
        return {"type": self.type, "price": dec_str(self.price)}


# ---------------------------------------------------------------- data grid
@dataclass(frozen=True, slots=True)
class GridColumn:
    """One grid column."""

    key: str
    label: str
    type: ColumnType = "text"

    def __post_init__(self) -> None:
        check_key("column key", self.key, E)
        check_text("column label", self.label, 1, 128, E)
        if self.type not in _COLUMN_TYPES:
            raise E(f"unknown column type {self.type!r}")

    def to_wire(self) -> dict[str, Any]:
        """Core `GridColumn` JSON shape."""
        return {"key": self.key, "label": self.label, "type": self.type}


def _cell_str(value: object) -> str:
    if isinstance(value, (bool, float)):
        raise E(f"cell of type {type(value).__name__} is not allowed")
    if isinstance(value, str):
        return value
    if isinstance(value, Decimal):
        if not value.is_finite():
            raise E("non-finite decimal cell")
        return dec_str(value)
    if isinstance(value, int):
        return str(value)
    if isinstance(value, datetime):
        raise E("datetime cell not allowed; use date")
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, Instrument):
        return str(value)
    raise E(f"unsupported cell type {type(value).__name__}")


def _check_cell(col: GridColumn, cell: str) -> None:
    t = col.type
    if t == "text":
        check_text(f"cell {col.key!r}", cell, 0, 1024, E)
        return
    if len(cell) > 64:
        raise E(f"cell {col.key!r} longer than 64 chars")
    ok = True
    if t == "decimal":
        ok = is_dec_str(cell)
    elif t == "integer":
        ok = is_int_str(cell)
    elif t == "date":
        parse_date(f"cell {col.key!r}", cell, E)
    else:
        try:
            Instrument.parse(cell)
        except Exception as e:
            raise E(f"cell {col.key!r}: {e}") from e
    if not ok:
        raise E(f"cell {cell!r} is not a valid {t} for column {col.key!r}")


@dataclass(frozen=True, slots=True)
class DataGridBlock:
    """Tabular data; cells become strings (Decimal/int/date/Instrument accepted)."""

    KIND: ClassVar[str] = "data_grid"
    columns: tuple[GridColumn, ...]
    rows: tuple[tuple[str, ...], ...]
    title: str | None = None

    def __post_init__(self) -> None:
        cols = tuple(self.columns)
        if not 1 <= len(cols) <= 64:
            raise E("grid needs 1..=64 columns")
        if not all(isinstance(c, GridColumn) for c in cols):
            raise E("columns must be GridColumn")
        if len({c.key for c in cols}) != len(cols):
            raise E("duplicate column key")
        opt_text("grid title", self.title, 128, E)
        rows = []
        for r in self.rows:
            if isinstance(r, str):
                raise E("row must be a sequence of cells")
            cells = tuple(_cell_str(c) for c in r)
            if len(cells) != len(cols):
                raise E(f"row length {len(cells)} != {len(cols)} columns")
            for col, cell in zip(cols, cells):
                _check_cell(col, cell)
            rows.append(cells)
        if len(rows) > 10_000:
            raise E("at most 10000 rows")
        _set(self, "columns", cols)
        _set(self, "rows", tuple(rows))

    def to_wire(self) -> dict[str, Any]:
        """Core `ArtifactBlock::DataGrid` JSON shape."""
        out: dict[str, Any] = {
            "kind": self.KIND,
            "columns": [c.to_wire() for c in self.columns],
            "rows": [list(r) for r in self.rows],
        }
        if self.title is not None:
            out["title"] = self.title
        return out


# ------------------------------------------------------------ chart overlay
@dataclass(frozen=True, slots=True)
class SeriesPoint:
    """One time/value point (`ts` must be tz-aware)."""

    ts: datetime
    value: Decimal

    def __post_init__(self) -> None:
        ts_wire("ts", self.ts, E)
        _set(self, "value", to_decimal("point value", self.value, E))

    def to_wire(self) -> dict[str, Any]:
        """Core `SeriesPoint` JSON shape."""
        return {"ts": ts_wire("ts", self.ts, E), "value": dec_str(self.value)}


@dataclass(frozen=True, slots=True)
class OverlaySeries:
    """Named series with strictly increasing timestamps."""

    name: str
    points: tuple[SeriesPoint, ...]

    def __post_init__(self) -> None:
        check_text("series name", self.name, 1, 64, E)
        pts = tuple(self.points)
        if len(pts) > 100_000:
            raise E("at most 100000 points per series")
        for a, b in itertools.pairwise(pts):
            if not b.ts > a.ts:
                raise E(f"series {self.name!r}: ts must be strictly increasing")
        _set(self, "points", pts)

    def to_wire(self) -> dict[str, Any]:
        """Core `OverlaySeries` JSON shape."""
        return {"name": self.name, "points": [p.to_wire() for p in self.points]}


@dataclass(frozen=True, slots=True)
class ChartMarker:
    """Marker glyph at (ts, price)."""

    ts: datetime
    price: Decimal
    shape: MarkerShape = "circle"
    label: str | None = None

    def __post_init__(self) -> None:
        ts_wire("ts", self.ts, E)
        _set(self, "price", to_decimal("marker price", self.price, E))
        if self.shape not in _SHAPES:
            raise E(f"unknown marker shape {self.shape!r}")
        opt_text("marker label", self.label, 64, E)

    def to_wire(self) -> dict[str, Any]:
        """Core `ChartMarker` JSON shape."""
        out: dict[str, Any] = {
            "ts": ts_wire("ts", self.ts, E),
            "price": dec_str(self.price),
            "shape": self.shape,
        }
        if self.label is not None:
            out["label"] = self.label
        return out


@dataclass(frozen=True, slots=True)
class ChartOverlayBlock:
    """Series and markers over a chart."""

    KIND: ClassVar[str] = "chart_overlay"
    instrument: Instrument
    series: tuple[OverlaySeries, ...] = ()
    markers: tuple[ChartMarker, ...] = ()

    def __post_init__(self) -> None:
        if not isinstance(self.instrument, Instrument):
            raise E("instrument must be Instrument")
        series, markers = tuple(self.series), tuple(self.markers)
        if len(series) > 16:
            raise E("at most 16 series")
        if len({s.name for s in series}) != len(series):
            raise E("duplicate series name")
        if len(markers) > 10_000:
            raise E("at most 10000 markers")
        if not series and not markers:
            raise E("chart overlay needs at least one series or marker")
        _set(self, "series", series)
        _set(self, "markers", markers)

    def to_wire(self) -> dict[str, Any]:
        """Core `ArtifactBlock::ChartOverlay` JSON shape."""
        return {
            "kind": self.KIND,
            "instrument": self.instrument.to_wire(),
            "series": [s.to_wire() for s in self.series],
            "markers": [m.to_wire() for m in self.markers],
        }


# ------------------------------------------------------------- metric strip
@dataclass(frozen=True, slots=True)
class Metric:
    """One headline metric."""

    label: str
    value: Decimal
    format: MetricFormat = "decimal"

    def __post_init__(self) -> None:
        check_text("metric label", self.label, 1, 64, E)
        _set(self, "value", to_decimal("metric value", self.value, E))
        if self.format not in _FORMATS:
            raise E(f"unknown metric format {self.format!r}")

    def to_wire(self) -> dict[str, Any]:
        """Core `Metric` JSON shape."""
        return {
            "label": self.label,
            "value": dec_str(self.value),
            "format": self.format,
        }


@dataclass(frozen=True, slots=True)
class MetricStripBlock:
    """Headline metrics (1..=32)."""

    KIND: ClassVar[str] = "metric_strip"
    metrics: tuple[Metric, ...]

    def __post_init__(self) -> None:
        ms = tuple(self.metrics)
        if not 1 <= len(ms) <= 32:
            raise E("metric strip needs 1..=32 metrics")
        _set(self, "metrics", ms)

    def to_wire(self) -> dict[str, Any]:
        """Core `ArtifactBlock::MetricStrip` JSON shape."""
        return {"kind": self.KIND, "metrics": [m.to_wire() for m in self.metrics]}


# ------------------------------------------------------------ basket / action
def _leg_symbol(inst: Instrument) -> str:
    sym = inst.symbol
    if inst.exchange in ("NSE", "BSE"):
        for suf in _EQ_SUFFIXES:
            if sym.endswith(suf) and len(sym) > len(suf):
                return sym[: -len(suf)]
    return sym


@dataclass(frozen=True, slots=True)
class BasketLeg:
    """One advisory order leg."""

    instrument: Instrument
    side: Side
    quantity: Decimal
    order_type: OrderType
    rationale: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.instrument, Instrument):
            raise E("instrument must be Instrument")
        if self.side not in ("buy", "sell"):
            raise E(f"side must be 'buy' or 'sell', got {self.side!r}")
        q = to_decimal("quantity", self.quantity, E)
        if q <= 0:
            raise E("quantity must be > 0")
        _set(self, "quantity", q)
        if not isinstance(self.order_type, OrderType):
            raise E("order_type must be OrderType")
        opt_text("rationale", self.rationale, 512, E)

    def to_wire(self) -> dict[str, Any]:
        """Core `BasketLeg` JSON shape."""
        out: dict[str, Any] = {
            "instrument": self.instrument.to_wire(),
            "side": self.side.upper(),
            "quantity": dec_str(self.quantity),
            "order_type": self.order_type.to_wire(),
        }
        if self.rationale is not None:
            out["rationale"] = self.rationale
        return out


@dataclass(frozen=True, slots=True)
class OrderBasketProposal:
    """Advisory basket; never a direct order (goes through the RiskEngine)."""

    extension_id: str
    title: str
    legs: tuple[BasketLeg, ...]

    def __post_init__(self) -> None:
        check_ext_id(self.extension_id, E)
        check_text("basket title", self.title, 1, 128, E)
        legs = tuple(self.legs)
        if not 1 <= len(legs) <= 200:
            raise E("basket needs 1..=200 legs")
        seen: set[tuple[str, str, str]] = set()
        for leg in legs:
            key = (leg.instrument.exchange, _leg_symbol(leg.instrument), leg.side)
            if key in seen:
                raise E(f"duplicate basket leg {key}")
            seen.add(key)
        _set(self, "legs", legs)

    def to_wire(self) -> dict[str, Any]:
        """Core `OrderBasketProposal` JSON shape."""
        return {
            "extension_id": self.extension_id,
            "title": self.title,
            "legs": [leg.to_wire() for leg in self.legs],
        }


@dataclass(frozen=True, slots=True)
class ActionProposalBlock:
    """Block carrying an advisory basket proposal."""

    KIND: ClassVar[str] = "action_proposal"
    basket: OrderBasketProposal

    def __post_init__(self) -> None:
        if not isinstance(self.basket, OrderBasketProposal):
            raise E("basket must be OrderBasketProposal")

    def to_wire(self) -> dict[str, Any]:
        """Core `ArtifactBlock::ActionProposal` JSON shape."""
        return {"kind": self.KIND, "basket": self.basket.to_wire()}


ArtifactBlock = (
    DataGridBlock | ChartOverlayBlock | MetricStripBlock | ActionProposalBlock
)
BLOCK_TYPES = (DataGridBlock, ChartOverlayBlock, MetricStripBlock, ActionProposalBlock)

__all__ = [
    "BLOCK_TYPES",
    "ActionProposalBlock",
    "ArtifactBlock",
    "BasketLeg",
    "ChartMarker",
    "ChartOverlayBlock",
    "DataGridBlock",
    "GridColumn",
    "Metric",
    "MetricStripBlock",
    "OrderBasketProposal",
    "OrderType",
    "OverlaySeries",
    "SeriesPoint",
]
