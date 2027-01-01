"""Generated per-tag namespaces: coverage of every REST operation and call shaping."""

from __future__ import annotations

import inspect
import json
from collections.abc import Mapping
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from tantra.client import AsyncClient, Client
from tantra.client import _resources as res

SPEC = (
    Path(__file__).resolve().parents[2].parent
    / "tantra-runtime/crates/tantra-runtime-server/schema/openapi.v2.json"
)


class FakeTransport:
    def __init__(self, reply: Any = None) -> None:
        self.calls: list[tuple[str, str, Mapping[str, str | None] | None, Any]] = []
        self.reply = reply

    def request(
        self,
        method: str,
        path: str,
        *,
        query: Mapping[str, str | None] | None = None,
        body: Mapping[str, Any] | None = None,
    ) -> Any:
        self.calls.append((method, path, query, body))
        return self.reply

    def close(self) -> None:
        pass


class AsyncFake:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str, Any, Any]] = []

    async def request(
        self,
        method: str,
        path: str,
        *,
        query: Mapping[str, str | None] | None = None,
        body: Mapping[str, Any] | None = None,
    ) -> Any:
        self.calls.append((method, path, query, body))
        return {"ok": True}

    async def aclose(self) -> None:
        pass


def _spec_ops() -> dict[str, tuple[str, str]]:
    doc = json.loads(SPEC.read_text(encoding="utf-8"))
    out: dict[str, tuple[str, str]] = {}
    for path, item in doc["paths"].items():
        for m, op in item.items():
            if "x-tantra-transport" not in op:
                out[op["operationId"]] = (m.upper(), path)
    return out


@pytest.mark.skipif(not SPEC.is_file(), reason="openapi.v2.json not checked out")
def test_every_rest_operation_has_exactly_one_method_sync_and_async() -> None:
    expected = _spec_ops()
    table = {op_id: (attr, name) for op_id, attr, name in res.METHODS}
    assert len(table) == len(res.METHODS)
    assert set(table) == set(expected)
    client = Client(FakeTransport())
    aclient = AsyncClient(AsyncFake())
    for op_id, (attr, name) in table.items():
        assert callable(getattr(getattr(client, attr), name)), op_id
        afn = getattr(getattr(aclient, attr), name)
        assert inspect.iscoroutinefunction(afn), op_id


def test_websocket_operations_are_not_generated() -> None:
    ids = {op_id for op_id, _, _ in res.METHODS}
    assert "getAcp" not in ids
    assert len(res.RESOURCE_ATTRS) >= 25


def test_namespace_collisions_are_suffixed_and_handwritten_methods_kept() -> None:
    client = Client(FakeTransport())
    assert callable(client.bars) and callable(client.portfolio)
    assert client.bars_api is not None and client.portfolio_api is not None
    assert client.orders is not None and client.trade_journal is not None


def test_get_funds_no_args() -> None:
    t = FakeTransport({"x": 1})
    assert Client(t).funds.get_funds() == {"x": 1}
    assert t.calls == [("GET", "/funds", None, None)]


def test_path_segment_is_quoted_and_patch_body_passes_through() -> None:
    t = FakeTransport()
    Client(t).orders.patch_orders_by_id(
        "NSE:INFY/1",
        body={"price": "10.5"},  # type: ignore[typeddict-unknown-key]
    )
    method, path, query, body = t.calls[0]
    assert (method, path, query) == ("PATCH", "/orders/NSE%3AINFY%2F1", None)
    assert body == {"price": "10.5"}


def test_query_stringification_and_keyword_params() -> None:
    t = FakeTransport()
    Client(t).trade_journal.list_trade_journal_trades(from_="2026-01-01", limit=50)
    _, path, query, _ = t.calls[0]
    assert path == "/trade-journal/trades"
    assert query == {"from": "2026-01-01", "to": None, "limit": "50", "cursor": None}
    t2 = FakeTransport()
    Client(t2).chat.get_chat_threads(archived=True)
    q2 = t2.calls[0][2]
    assert q2 is not None and q2["archived"] == "true"


def test_post_body_decimal_passthrough_and_float_rejected() -> None:
    t = FakeTransport()
    c = Client(t)
    c.alerts.post_alerts(
        body={"instrumentId": "NSE:X", "price": Decimal("1.5"), "workspaceId": "w"}  # type: ignore[typeddict-item]
    )
    assert t.calls[0][3]["price"] == Decimal("1.5")
    with pytest.raises(TypeError, match="float"):
        c.alerts.post_alerts(
            body={"instrumentId": "NSE:X", "price": 1.5, "workspaceId": "w"}  # type: ignore[typeddict-item]
        )
    assert len(t.calls) == 1


def test_async_namespace_shapes_calls() -> None:
    import asyncio

    t = AsyncFake()

    async def go() -> None:
        c = AsyncClient(t)
        await c.funds.get_funds()
        await c.orders.patch_orders_by_id("NSE:INFY", body={"qty": "1"})  # type: ignore[typeddict-unknown-key]
        with pytest.raises(TypeError):
            await c.orders.patch_orders_by_id("a", body={"qty": 1.0})  # type: ignore[typeddict-unknown-key]

    asyncio.run(go())
    assert t.calls[0][:2] == ("GET", "/funds")
    assert t.calls[1][:2] == ("PATCH", "/orders/NSE%3AINFY")


def test_float_query_and_path_values_are_refused() -> None:
    from tantra.client._common import query_value, seg

    with pytest.raises(TypeError):
        query_value(0.1)  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        seg(1.5)  # type: ignore[arg-type]
    assert query_value(5) == "5"
    assert query_value(True) == "true"


def test_dot_segments_cannot_retarget_the_path() -> None:
    from tantra.client._common import seg

    assert seg("..") == "%2E%2E"
    assert seg(".") == "%2E"
    assert seg("a..b") == "a..b"
    assert seg("NSE:INFY") == "NSE%3AINFY"
    assert seg("x/../y") == "x%2F..%2Fy"


def test_non_finite_json_numbers_are_refused() -> None:
    from decimal import Decimal

    from tantra.client._common import loads_json

    assert loads_json('{"p": 1.5}') == {"p": Decimal("1.5")}
    for bad in ('{"p": NaN}', '{"p": Infinity}', '{"p": -Infinity}'):
        with pytest.raises(ValueError):
            loads_json(bad)
