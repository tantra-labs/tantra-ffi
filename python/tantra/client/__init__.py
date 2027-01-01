"""REST client for the Tantra runtime's ``/api/v2`` contract (the sync client is stdlib only).

Every ``/api/v2`` operation is also reachable through generated per-tag namespaces
(``client.orders.place_order(...)``, ``client.funds.get_funds()``); a tag whose name
collides with a hand-written ``Client`` method gets an ``_api`` suffix (``client.bars_api``,
``client.portfolio_api``). :class:`AsyncClient` (``pip install 'tantra[async]'``) offers the
same namespaces plus WebSocket ``stream()``/``acp()`` sessions.

Money is never a ``float``: JSON numbers are parsed to ``Decimal`` and Decimals are sent
as strings. Only canonical (non-redirected) paths are called.
"""

from __future__ import annotations

import json
import os
import time
from collections.abc import Mapping
from dataclasses import dataclass, field
from decimal import Decimal
from types import TracebackType
from typing import Any

from ._async import AsyncClient
from ._common import AsyncTransport, no_floats, seg
from ._config import RuntimeConfigError, RuntimeEndpoint, load_runtime_endpoint
from ._http import ClientError, HttpTransport, Transport
from ._inproc import InprocTransport
from ._models import (
    ExpiryHedgeRequest,
    ExpiryHedgeResponse,
    StrategyLoopRequest,
    StrategyLoopResponse,
    StrategySweepRequest,
    StrategySweepResponse,
)
from ._ops import OPENAPI_SHA256
from ._resources import SyncNamespaces

__all__ = [
    "OPENAPI_SHA256",
    "AsyncClient",
    "AsyncTransport",
    "BacktestResult",
    "Client",
    "ClientError",
    "RuntimeConfigError",
    "RuntimeEndpoint",
    "Transport",
    "load_runtime_endpoint",
]

_TERMINAL = {"completed", "succeeded", "failed", "cancelled", "interrupted"}
_MONEY_FIELDS = ("initial_capital", "commission_per_fill", "slippage_bps")


@dataclass(frozen=True)
class BacktestResult:
    """A backtest run manifest; ``status`` is ``None`` when the manifest has no status key."""

    run_id: str
    status: str | None
    manifest: Mapping[str, Any] = field(default_factory=dict)


_seg = seg


def _money(name: str, value: object) -> str:
    if isinstance(value, (bool, float)):
        raise TypeError(
            f"{name} must be Decimal, int or str, not {type(value).__name__}"
        )
    if isinstance(value, Decimal | int | str):
        return str(value)
    raise TypeError(f"{name} must be Decimal, int or str, not {type(value).__name__}")


_no_floats = no_floats


class Client(SyncNamespaces):
    """Synchronous client for ``/api/v2``. Build with :meth:`http` or :meth:`from_config`."""

    def __init__(self, transport: Transport) -> None:
        self._t = transport
        self._attach(transport)

    def __repr__(self) -> str:
        return f"Client({self._t!r})"

    # -- constructors ------------------------------------------------------------------
    @classmethod
    def http(
        cls, base_url: str, *, token: str | None = None, timeout: float = 30.0
    ) -> Client:
        return cls(HttpTransport(base_url, token, timeout))

    @classmethod
    def from_config(
        cls, path: str | os.PathLike[str] | None = None, *, timeout: float = 30.0
    ) -> Client:
        try:
            ep = load_runtime_endpoint(path)
        except RuntimeConfigError as exc:
            raise ClientError(0, "config_error", str(exc)) from exc
        if not ep.url:
            raise ClientError(0, "not_configured", "no runtime.url in tantra.jsonc")
        return cls.http(ep.url, token=ep.token, timeout=timeout)

    @classmethod
    def inproc(
        cls,
        data_dir: str | os.PathLike[str],
        *,
        token: str | None = None,
        journals_dir: str | os.PathLike[str] | None = None,
        profiles_dir: str | os.PathLike[str] | None = None,
        portfolios_dir: str | os.PathLike[str] | None = None,
        tokens_file: str | os.PathLike[str] | None = None,
    ) -> Client:
        """Run the runtime in-process (same ``/api/v2`` contract and errors)."""
        return cls(
            InprocTransport(
                data_dir,
                token=token,
                journals_dir=journals_dir,
                profiles_dir=profiles_dir,
                portfolios_dir=portfolios_dir,
                tokens_file=tokens_file,
            )
        )

    # -- lifecycle ---------------------------------------------------------------------
    def close(self) -> None:
        """Release the transport (the in-process runtime drains its run workers)."""
        self._t.close()

    def __enter__(self) -> Client:  # noqa: PYI034 (Self needs 3.11)
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self.close()

    # -- read routes -------------------------------------------------------------------
    def health(self) -> Any:
        return self._t.request("GET", "/health")

    def bars(
        self, id: str, tf: str = "1d", from_: str | None = None, to: str | None = None
    ) -> Any:
        return self._t.request(
            "GET", f"/bars/{_seg(id)}", query={"tf": tf, "from": from_, "to": to}
        )

    def screener_scans(
        self,
        filters: Any,
        universe: Any,
        tf: str | None = None,
        as_of: str | None = None,
    ) -> Any:
        def enc(v: Any) -> str:
            return v if isinstance(v, str) else json.dumps(v, default=str)

        return self._t.request(
            "GET",
            "/screener/scans",
            query={
                "filters": enc(filters),
                "universe": enc(universe),
                "tf": tf,
                "as_of": as_of,
            },
        )

    def strategy_loop_evaluate(self, req: StrategyLoopRequest) -> StrategyLoopResponse:
        out: StrategyLoopResponse = self._t.request(
            "POST", "/studies/strategy-loop/evaluate", body=req
        )
        return out

    def strategy_loop_sweep(self, req: StrategySweepRequest) -> StrategySweepResponse:
        out: StrategySweepResponse = self._t.request(
            "POST", "/studies/strategy-loop/sweep", body=req
        )
        return out

    def recommend_hedge(self, req: ExpiryHedgeRequest) -> ExpiryHedgeResponse:
        out: ExpiryHedgeResponse = self._t.request(
            "POST", "/studies/strategy-loop/recommend-hedge", body=req
        )
        return out

    # -- backtests ---------------------------------------------------------------------
    def run_backtest(
        self,
        *,
        timeout: float = 60.0,
        poll_interval: float = 0.5,
        **fields: Any,
    ) -> BacktestResult:
        """Start a backtest and poll until it reaches a terminal state."""
        body: dict[str, Any] = dict(fields)
        for name in _MONEY_FIELDS:
            if name in body:
                body[name] = _money(name, body[name])
        manifest = self._t.request("POST", "/backtests", body=body)
        run_id = str(manifest["run_id"])
        deadline = time.monotonic() + timeout
        while True:
            status = _status(manifest)
            if status is None or status in _TERMINAL:
                return BacktestResult(run_id, status, manifest)
            if time.monotonic() >= deadline:
                raise ClientError(
                    0, "timeout", f"backtest {run_id} still {status} after {timeout}s"
                )
            time.sleep(poll_interval)
            manifest = self.backtest(run_id)

    def backtest(self, run_id: str) -> Any:
        return self._t.request("GET", f"/backtests/{_seg(run_id)}")

    def backtest_journal(self, run_id: str) -> Any:
        return self._t.request("GET", f"/backtests/{_seg(run_id)}/journal")

    def run_cashflow_backtest(
        self,
        cashflow_schedule: Mapping[str, Any],
        *,
        timeout: float = 60.0,
        poll_interval: float = 0.5,
        **fields: Any,
    ) -> BacktestResult:
        """Run a SIP / scheduled-contribution backtest (``BacktestRequest.cashflow_schedule``).

        ``cashflow_schedule`` is a canonical ``tantra_core::CashFlowSchedule`` (see
        ``schema/domain_schema.json``); the manifest reports ``xirr`` / ``twrr`` /
        ``total_contributed`` when the run completes.
        """
        _no_floats("cashflow_schedule", cashflow_schedule)
        return self.run_backtest(
            timeout=timeout,
            poll_interval=poll_interval,
            cashflow_schedule=dict(cashflow_schedule),
            **fields,
        )

    # -- portfolios (caller-scoped SSOT, runtime plan 0014 Phase A) ----------------------
    # Responses are untyped (``Any``) until the runtime's openapi.v2.json carries
    # request/response schemas for these routes: tantra-runtime/docs/gaps/0023-single-route-inventory.md.
    def portfolio_summary(self) -> Any:
        """The caller's valued portfolio (``GET /portfolio``): ``cash``, ``equity``,
        ``holdings`` (``instrument``, ``quantity``, ``market_value``) and ``positions``."""
        return self._t.request("GET", "/portfolio")

    def list_portfolios(self) -> Any:
        return self._t.request("GET", "/portfolios")

    def portfolio(self, portfolio_id: str) -> Any:
        return self._t.request("GET", f"/portfolios/{_seg(portfolio_id)}")

    def portfolio_risk(self, portfolio_id: str) -> Any:
        return self._t.request("GET", f"/portfolios/{_seg(portfolio_id)}/risk")

    def evaluate_portfolio_impact(
        self,
        portfolio_id: str,
        trades: list[Mapping[str, Any]],
        limits: Mapping[str, Any] | None = None,
    ) -> Any:
        """Before/after concentration of proposed trades (``POST /portfolios/{id}/impact``).

        Each trade is ``{"instrument": InstrumentId, "side": "BUY"|"SELL",
        "quantity": Decimal, "price": Decimal | None}``; ``limits`` is a
        ``tantra_risk::ConcentrationLimits`` (unset limits are not enforced).
        """
        body: dict[str, Any] = {"trades": [dict(t) for t in trades]}
        if limits is not None:
            body["limits"] = dict(limits)
        _no_floats("impact", body)
        return self._t.request(
            "POST", f"/portfolios/{_seg(portfolio_id)}/impact", body=body
        )

    # -- research dossiers (runtime plan 0014 Phase B) -----------------------------------
    def list_research_dossiers(self, limit: int | None = None) -> Any:
        return self._t.request(
            "GET",
            "/research/dossiers",
            query={"limit": None if limit is None else str(limit)},
        )

    def research_dossier(self, dossier_id: str) -> Any:
        return self._t.request("GET", f"/research/dossiers/{_seg(dossier_id)}")

    def publish_research_dossier(self, dossier: Mapping[str, Any]) -> Any:
        """Publish a ``tantra_research::ResearchDossier``; the runtime pushes it to the live
        Research tab over ``/api/v2/stream`` (``research`` channel).

        Validate locally first with ``tantra.research.validate_research_dossier``.
        """
        _no_floats("dossier", dossier)
        return self._t.request("POST", "/research/dossiers", body=dict(dossier))


def _status(manifest: Any) -> str | None:
    if not isinstance(manifest, Mapping):
        return None
    for key in ("status", "state"):
        v = manifest.get(key)
        if isinstance(v, str):
            return v.lower()
    return None
