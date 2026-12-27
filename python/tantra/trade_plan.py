"""Typed Python wrappers over the native ``tantra.trade_plan`` bindings."""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from decimal import Decimal
from typing import Any, TypeAlias

from tantra import _tantra
from tantra._tantra import ConversionError

__all__ = [
    "TradeManager",
    "analyze_chart_patterns",
    "list_presets",
    "plan_trade",
    "preset_spec",
]

_Amount: TypeAlias = Decimal | str | int
_Json: TypeAlias = Mapping[str, Any] | str
_JsonSeq: TypeAlias = Sequence[Mapping[str, Any]] | str


def _default(obj: object) -> str:
    if isinstance(obj, Decimal):
        return str(obj)
    raise TypeError(f"not JSON serialisable: {type(obj).__name__}")


def _reject_floats(obj: object) -> None:
    if isinstance(obj, float):
        raise ConversionError(
            "float is not accepted in trade_plan payloads (zero-floats policy); "
            "pass a decimal.Decimal or a string"
        )
    if isinstance(obj, Mapping):
        for k, v in obj.items():
            _reject_floats(k)
            _reject_floats(v)
    elif isinstance(obj, Sequence) and not isinstance(obj, (str, bytes, bytearray)):
        for item in obj:
            _reject_floats(item)


def _dump(value: _Json | _JsonSeq) -> str:
    if isinstance(value, str):
        return value
    _reject_floats(value)
    return json.dumps(value, default=_default)


def _load_dict(text: str) -> dict[str, Any]:
    out: dict[str, Any] = json.loads(text, parse_float=Decimal)
    return out


def _load_list(text: str) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = json.loads(text, parse_float=Decimal)
    return out


def _to_decimal_str(value: _Amount) -> str:
    if isinstance(value, bool):
        raise ConversionError(
            "bool is not accepted as a decimal (zero-floats policy); "
            "pass a decimal.Decimal or a string"
        )
    if isinstance(value, float):
        raise ConversionError(
            "float is not accepted as a decimal (zero-floats policy); "
            "pass a decimal.Decimal or a string"
        )
    if isinstance(value, (Decimal, str, int)):
        return str(value)
    raise TypeError(f"unsupported decimal input type: {type(value).__name__}")


def list_presets() -> list[str]:
    """Return the canonical trade-plan preset names."""
    return list(_tantra.list_trade_plan_presets())


def preset_spec(name: str) -> dict[str, Any]:
    """Return the canonical ``TradePlanSpec`` dictionary for ``name``."""
    return _load_dict(_tantra.trade_plan_preset_json(name))


def plan_trade(spec: _Json, inputs: _Json, budget: _Json) -> dict[str, Any]:
    """Build a quantized, risk-sized ``TradePlan`` from spec, inputs, and budget."""
    return _load_dict(_tantra.plan_trade_json(_dump(spec), _dump(inputs), _dump(budget)))


def analyze_chart_patterns(bars: _JsonSeq, timeframe: str) -> list[dict[str, Any]]:
    """Scan ``bars`` causally for chart patterns at ``timeframe``."""
    return _load_list(_tantra.analyze_chart_patterns_json(_dump(bars), timeframe))


class TradeManager:
    """Stateful, deterministic lifecycle manager for an executed ``TradePlan``."""

    def __init__(self, plan: _Json, *, _native: _tantra.TradeManager | None = None) -> None:
        if _native is not None:
            self._inner = _native
        else:
            self._inner = _tantra.TradeManager(_dump(plan))

    def on_entry_fill(self, fill_price: _Amount, fill_qty: _Amount, ts_iso: str) -> None:
        self._inner.on_entry_fill(_to_decimal_str(fill_price), _to_decimal_str(fill_qty), ts_iso)

    def on_bar(self, bar: _Json, snapshot: _Json) -> list[dict[str, Any]]:
        return _load_list(self._inner.on_bar(_dump(bar), _dump(snapshot)))

    def on_session_close(
        self, timeframe: str, bar: _Json, snapshot: _Json
    ) -> list[dict[str, Any]]:
        return _load_list(self._inner.on_session_close(timeframe, _dump(bar), _dump(snapshot)))

    def remaining_qty(self) -> Decimal:
        return Decimal(self._inner.remaining_qty())

    def current_stop(self) -> Decimal:
        return Decimal(self._inner.current_stop())

    def is_closed(self) -> bool:
        return self._inner.is_closed()

    def to_json(self) -> str:
        return self._inner.to_json()

    @classmethod
    def from_json(cls, s: str) -> TradeManager:
        return cls("", _native=_tantra.TradeManager.from_json(s))
