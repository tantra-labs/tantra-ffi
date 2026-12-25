"""Shared helpers and re-exports for Tantra core domain types.

The compiled ``tantra._tantra`` extension exposes canonical value objects
(``Price``, ``Quantity``, ``InstrumentId``, ...) with exact decimal arithmetic.
This module adds small ergonomic helpers on top of that surface.
"""

from decimal import Decimal, InvalidOperation

from tantra import _tantra

# --- Re-exports of the compiled core types -----------------------------------
Price = _tantra.Price
Quantity = _tantra.Quantity
Currency = _tantra.Currency
Exchange = _tantra.Exchange
InstrumentId = _tantra.InstrumentId
OrderSide = _tantra.OrderSide
OrderStatus = _tantra.OrderStatus
TimeInForce = _tantra.TimeInForce
DepthLevel = _tantra.DepthLevel
Bar = _tantra.Bar
Tick = _tantra.Tick
OrderRequest = _tantra.OrderRequest
OrderAck = _tantra.OrderAck
FillReport = _tantra.FillReport
OrderEvent = _tantra.OrderEvent
Decision = _tantra.Decision
RiskEngine = _tantra.RiskEngine
StrategyRunner = _tantra.StrategyRunner
RunSummary = _tantra.RunSummary
TantraError = _tantra.TantraError
RiskRefused = _tantra.RiskRefused
ConversionError = _tantra.ConversionError

DEFAULT_EXCHANGE = "NSE"

__all__ = [
    "DEFAULT_EXCHANGE",
    "Bar",
    "ConversionError",
    "Currency",
    "Decision",
    "DepthLevel",
    "Exchange",
    "FillReport",
    "InstrumentId",
    "OrderAck",
    "OrderEvent",
    "OrderRequest",
    "OrderSide",
    "OrderStatus",
    "Price",
    "Quantity",
    "RiskEngine",
    "RiskRefused",
    "RunSummary",
    "StrategyRunner",
    "TantraError",
    "Tick",
    "TimeInForce",
    "instrument_id",
    "to_decimal",
]


_MAX_SCALE = 28  # rust_decimal maximum scale
_MAX_MAGNITUDE = 2**96  # rust_decimal range: |x| < 79228162514264337593543950336


def to_decimal(value: Decimal | int | str | Price | Quantity) -> Decimal:
    """Coerce ``value`` into an exact, finite ``decimal.Decimal``.

    Accepts ``Decimal``, ``str`` (plain or exponent notation), ``int`` and the
    compiled ``Price``/``Quantity`` value objects (via ``.to_str()``). Floats
    and ``bool`` raise :class:`ConversionError` (zero-floats policy), as do
    NaN/Infinity and malformed text.
    """
    if isinstance(value, (bool, float)):
        raise ConversionError(
            f"{type(value).__name__} is not accepted as a decimal "
            "(zero-floats policy); pass a decimal.Decimal or a string"
        )
    if isinstance(value, Decimal):
        result = value
    elif isinstance(value, (str, int)):
        try:
            result = Decimal(value.strip() if isinstance(value, str) else value)
        except InvalidOperation as exc:
            raise ConversionError(f"invalid decimal {value!r}") from exc
    elif hasattr(value, "to_str"):
        result = Decimal(value.to_str())
    else:
        raise ConversionError(
            f"unsupported decimal input type {type(value).__name__}; "
            "pass a decimal.Decimal, str or int"
        )
    if not result.is_finite():
        raise ConversionError("invalid decimal: NaN and Infinity are not accepted")
    text = value if isinstance(value, str) else format(result, "f")
    exponent = result.as_tuple().exponent
    if isinstance(exponent, int) and -exponent > _MAX_SCALE:
        raise ConversionError(f"decimal {text!r} exceeds the maximum scale of {_MAX_SCALE}")
    if result.copy_abs() >= _MAX_MAGNITUDE:  # copy_abs: no context rounding
        raise ConversionError(f"decimal {text!r} exceeds the maximum magnitude (2^96)")
    return result


def instrument_id(symbol: str) -> InstrumentId:
    """Build an :class:`InstrumentId` from ``"EXCHANGE:SYMBOL"`` or ``"SYMBOL"``.

    Symbols without an exchange prefix default to ``NSE``.
    """
    if ":" in symbol:
        return InstrumentId.from_str(symbol)
    return InstrumentId(DEFAULT_EXCHANGE, symbol)
