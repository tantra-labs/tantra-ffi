"""Parity of the ``tantra.options`` facade with the Rust pricing kernel.

Golden values in ``golden/options_golden.json`` were generated once by calling the
Rust natives directly (``tantra._tantra.bs_price`` / ``bs_greeks`` /
``implied_volatility``) after ``maturin develop --profile prod``, with the Python
unit rescaling (theta/365, vega/100, rho/100) applied; values are stored as strings.
"""

import json
from decimal import Decimal
from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st
from tantra.options import OptionKind, bs_greeks, bs_price, implied_volatility

GOLDEN = json.loads(
    (Path(__file__).parent / "golden" / "options_golden.json").read_text()
)


def _args(c: dict[str, str]) -> tuple[OptionKind, Decimal, Decimal, Decimal, Decimal]:
    return (
        OptionKind(c["kind"]),
        Decimal(c["spot"]),
        Decimal(c["strike"]),
        Decimal(c["tau"]),
        Decimal(c["iv"]),
    )


def test_golden_has_enough_cases() -> None:
    assert len(GOLDEN["cases"]) >= 12


def test_price_and_greeks_match_golden() -> None:
    for c in GOLDEN["cases"]:
        kind, spot, strike, tau, iv = _args(c)
        r, q, model = Decimal(c["r"]), Decimal(c["q"]), c["model"]
        assert bs_price(kind, spot, strike, tau, iv, r, q, model) == Decimal(c["price"])
        g = bs_greeks(kind, spot, strike, tau, iv, r, q, model)
        for name in ("price", "delta", "gamma", "theta", "vega", "rho"):
            assert getattr(g, name) == Decimal(c["greeks"][name]), (c, name)


def test_implied_volatility_matches_golden() -> None:
    for c in GOLDEN["iv"]:
        got = implied_volatility(
            Decimal(c["price"]),
            Decimal(c["spot"]),
            Decimal(c["strike"]),
            Decimal(c["tau"]),
            Decimal(c["r"]),
            OptionKind(c["kind"]),
            q=Decimal(c["q"]),
            model=c["model"],
        )
        assert got == Decimal(c["iv"])


def test_black76_ignores_dividend_yield() -> None:
    a = bs_price(
        OptionKind.CALL,
        Decimal(100),
        Decimal(95),
        Decimal(1),
        Decimal("0.2"),
        model="black76",
    )
    b = bs_price(
        OptionKind.CALL,
        Decimal(100),
        Decimal(95),
        Decimal(1),
        Decimal("0.2"),
        q=Decimal("0.05"),
        model="black76",
    )
    assert a == b


def test_expired_returns_intrinsic() -> None:
    assert bs_price(
        OptionKind.CALL, Decimal(110), Decimal(100), Decimal(0), Decimal("0.2")
    ) == Decimal(10)
    assert (
        implied_volatility(Decimal(1), Decimal(100), Decimal(100), Decimal(0)) is None
    )


@settings(max_examples=40, deadline=None)
@given(
    sigma=st.decimals(min_value=Decimal("0.1"), max_value=Decimal("0.8"), places=2),
    strike=st.integers(min_value=90, max_value=110),
    kind=st.sampled_from(list(OptionKind)),
)
def test_iv_round_trip(sigma: Decimal, strike: int, kind: OptionKind) -> None:
    spot, tau, r = Decimal(100), Decimal(1), Decimal("0.05")
    p = bs_price(kind, spot, Decimal(strike), tau, sigma, r)
    iv = implied_volatility(p, spot, Decimal(strike), tau, r, kind)
    assert iv is not None
    assert abs(iv - sigma) < Decimal("1e-6")
