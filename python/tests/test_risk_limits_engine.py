"""RiskEngine constructed from native RiskLimits (gap 0003)."""

from tantra import _tantra


def test_engine_accepts_limits() -> None:
    limits = _tantra.RiskLimits.from_dict({"max_notional": "5000"})
    engine = _tantra.RiskEngine(limits)
    assert engine.is_halted() is False


def test_engine_default_without_limits() -> None:
    assert _tantra.RiskEngine().is_halted() is False
