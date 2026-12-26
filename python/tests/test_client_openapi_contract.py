"""Contract tests pinning ``tantra.client`` generated artifacts to ``openapi.v2.json``."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from tantra.client import OPENAPI_SHA256
from tantra.client._models import TradingStateRequest
from tantra.client._ops import (
    GET_HEALTH,
    OPERATIONS,
    OPS,
    POST_BACKTESTS,
    PUT_TRADING_STATE,
)

FFI_ROOT = Path(__file__).resolve().parents[2]
SCHEMA_PATH = (
    FFI_ROOT.parent
    / "tantra-runtime/crates/tantra-runtime-server/schema/openapi.v2.json"
)
_HTTP_METHODS = {"get", "post", "put", "patch", "delete", "head", "options", "trace"}


def test_generated_models_and_ops_invariants() -> None:
    assert len(OPENAPI_SHA256) == 64
    assert all(ch in "0123456789abcdef" for ch in OPENAPI_SHA256)
    assert "override_limit_halt" in TradingStateRequest.__annotations__
    assert GET_HEALTH["method"] == "GET"
    assert GET_HEALTH["path"] == "/health"
    assert POST_BACKTESTS["method"] == "POST"
    assert POST_BACKTESTS["path"] == "/backtests"
    assert PUT_TRADING_STATE["method"] == "PUT"
    assert PUT_TRADING_STATE["path"] == "/trading-state"
    assert len(OPS) == len(OPERATIONS)
    for op in OPERATIONS:
        assert OPS[op["id"]] == op
    assert not (FFI_ROOT / "schema/openapi.json").exists()


def test_client_ops_match_runtime_openapi_v2() -> None:
    if not SCHEMA_PATH.is_file():
        pytest.skip(f"sibling runtime schema absent: {SCHEMA_PATH}")

    raw_bytes = SCHEMA_PATH.read_bytes()
    assert hashlib.sha256(raw_bytes).hexdigest() == OPENAPI_SHA256

    doc = json.loads(raw_bytes.decode("utf-8"))
    expected: list[tuple[str, str, str]] = []
    for path, item in (doc.get("paths") or {}).items():
        if not isinstance(item, dict):
            continue
        for method_key, op_obj in item.items():
            if method_key.lower() in _HTTP_METHODS and isinstance(op_obj, dict):
                expected.append(
                    (
                        method_key.upper(),
                        path,
                        str(op_obj.get("operationId") or f"{method_key.lower()}_{path}"),
                    )
                )
    expected.sort(key=lambda e: (e[1], e[0]))

    assert len(OPERATIONS) == len(expected)
    assert [(op["method"], op["path"]) for op in OPERATIONS] == [
        (method, path) for method, path, _ in expected
    ]
    assert [op["id"] for op in OPERATIONS] == [op_id for _, _, op_id in expected]
