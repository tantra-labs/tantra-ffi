"""Backend environment variable: ``TANTRA_SIM_BACKEND`` with a deprecated legacy alias."""

from __future__ import annotations

import pytest
from tantra.backtest.simulated import (
    BACKEND_ENV,
    LEGACY_BACKEND_ENV,
    _backend_env_value,
)


def test_new_name_wins_over_legacy(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(BACKEND_ENV, "python")
    monkeypatch.setenv(LEGACY_BACKEND_ENV, "native")
    assert _backend_env_value() == (BACKEND_ENV, "python")


def test_legacy_alone_works_and_warns(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(BACKEND_ENV, raising=False)
    monkeypatch.setenv(LEGACY_BACKEND_ENV, "python")
    with pytest.warns(DeprecationWarning, match="TANTRA_SIM_BACKEND"):
        assert _backend_env_value() == (LEGACY_BACKEND_ENV, "python")


def test_unset_returns_none(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(BACKEND_ENV, raising=False)
    monkeypatch.delenv(LEGACY_BACKEND_ENV, raising=False)
    assert _backend_env_value() == (BACKEND_ENV, None)
