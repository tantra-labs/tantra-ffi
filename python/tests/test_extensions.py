"""`tantra.extensions` SDK: wire shapes against domain_schema.json, negatives, runner."""

from __future__ import annotations

import datetime as dt
import json
from collections.abc import Callable, Iterator
from decimal import Decimal
from pathlib import Path
from typing import Any

import pyarrow as pa
import pytest
import tantra
from jsonschema import Draft7Validator
from tantra import extensions as ex
from tantra.extensions import _registry

SCHEMA = json.loads(
    (Path(__file__).parents[2] / "schema" / "domain_schema.json").read_text()
)
UTC = dt.timezone.utc
T0 = dt.datetime(2027, 1, 1, 9, 15, tzinfo=UTC)
T1 = dt.datetime(2027, 1, 1, 9, 20, tzinfo=UTC)
INFY = ex.Instrument.parse("NSE:INFY")


def check(name: str, wire: Any) -> None:
    schema = {"$ref": f"#/definitions/{name}", "definitions": SCHEMA["definitions"]}
    Draft7Validator(schema).validate(wire)


@pytest.fixture(autouse=True)
def _clean_registry() -> Iterator[None]:
    _registry._reset_registry()
    yield
    _registry._reset_registry()


def all_params() -> list[ex.Param]:
    return [
        ex.Param.integer("n", label="N", min=1, max=10, default=5, required=True),
        ex.Param.decimal(
            "thr", label="Thr", min=Decimal(0), max=100, default=Decimal("1.5")
        ),
        ex.Param.boolean("flag", label="Flag", default=True),
        ex.Param.choice("mode", label="Mode", options=["a", "b"], default="a"),
        ex.Param.text("note", label="Note", max_len=32, default="hi", description="d"),
        ex.Param.instrument("inst", label="Inst", default=INFY),
        ex.Param.universe("uni", label="Uni", default="NIFTY50"),
        ex.Param.date("asof", label="As of", default=dt.date(2027, 1, 1)),
    ]


def basket(ext_id: str = "demo.ext") -> ex.OrderBasketProposal:
    return ex.OrderBasketProposal(
        ext_id,
        "Rebalance",
        (
            ex.BasketLeg(INFY, "buy", Decimal(10), ex.OrderType.market(), "why"),
            ex.BasketLeg(
                INFY, "sell", Decimal(5), ex.OrderType.limit(Decimal("1500.5"))
            ),
            ex.BasketLeg(
                ex.Instrument("NSE", "TCS"),
                "buy",
                Decimal(1),
                ex.OrderType.stop_loss(Decimal(9)),
            ),
            ex.BasketLeg(
                ex.Instrument("BSE", "X"),
                "buy",
                Decimal(1),
                ex.OrderType.stop_limit(Decimal(9), Decimal(8)),
            ),
        ),
    )


def all_blocks() -> list[ex.ArtifactBlock]:
    return [
        ex.DataGridBlock(
            (
                ex.GridColumn("sym", "Symbol", "instrument"),
                ex.GridColumn("px", "Price", "decimal"),
                ex.GridColumn("qty", "Qty", "integer"),
                ex.GridColumn("d", "Date", "date"),
                ex.GridColumn("t", "Text"),
            ),
            (("NSE:INFY", Decimal("1.50"), 3, dt.date(2027, 1, 1), "x"),),  # type: ignore[arg-type]
            title="Grid",
        ),
        ex.ChartOverlayBlock(
            INFY,
            (
                ex.OverlaySeries(
                    "s", (ex.SeriesPoint(T0, Decimal(1)), ex.SeriesPoint(T1, 2))
                ),
            ),
            (ex.ChartMarker(T0, Decimal(1), "arrow_up", "buy"),),
        ),
        ex.MetricStripBlock((ex.Metric("Sharpe", Decimal("1.2"), "decimal"),)),
        ex.ActionProposalBlock(basket()),
    ]


def test_manifest_and_blocks_match_core_schema() -> None:
    @ex.extension(
        id="demo.ext",
        version="1.0.0",
        kind="study",
        title="Demo",
        description="desc",
        params=all_params(),
        outputs=["data_grid", "chart_overlay", "metric_strip", "action_proposal"],
    )
    def fn(ctx: ex.ExtensionContext) -> list[ex.ArtifactBlock]:
        return all_blocks()

    (manifest,) = ex.manifests()
    check("ExtensionManifest", manifest.to_wire())
    assert ex.get("demo.ext") is manifest
    for block in all_blocks():
        check("ArtifactBlock", block.to_wire())
    wires = ex.run_extension("demo.ext", {"n": 3, "thr": "2.5"}, {})
    assert [w["kind"] for w in wires] == [
        "data_grid",
        "chart_overlay",
        "metric_strip",
        "action_proposal",
    ]
    for w in wires:
        check("ArtifactBlock", w)
    assert wires[0]["rows"] == [["NSE:INFY", "1.50", "3", "2027-01-01", "x"]]
    assert wires[3]["basket"]["legs"][0]["side"] == "BUY"
    check("OrderBasketProposal", basket().to_wire())


def test_top_level_exports() -> None:
    assert tantra.extension is ex.extension
    assert tantra.extensions is ex


def test_params_typed_in_context() -> None:
    seen: dict[str, object] = {}

    @ex.extension(
        id="p",
        version="0.0.1",
        kind="screener",
        title="P",
        params=all_params(),
        outputs=["metric_strip"],
    )
    def fn(ctx: ex.ExtensionContext) -> list[ex.ArtifactBlock]:
        seen.update(ctx.params)
        return [ex.MetricStripBlock((ex.Metric("m", 1),))]

    ex.run_extension("p", {"n": 2, "inst": "NSE:TCS", "asof": "2026-12-31"}, {})
    assert seen["n"] == 2
    assert seen["thr"] == Decimal("1.5")
    assert seen["flag"] is True
    assert seen["inst"] == ex.Instrument("NSE", "TCS")
    assert seen["asof"] == dt.date(2026, 12, 31)


def _decl(**kw: Any) -> Callable[..., Any]:
    base: dict[str, Any] = {
        "id": "neg",
        "version": "1.0.0",
        "kind": "study",
        "title": "T",
        "outputs": ["metric_strip"],
    }
    base.update(kw)
    return ex.extension(**base)


@pytest.mark.parametrize(
    ("build", "exc"),
    [
        (lambda: ex.Param.decimal("a", label="A", default=1.5), ex.ManifestError),  # type: ignore[arg-type]
        (lambda: ex.Param.integer("a", label="A", default=True), ex.ManifestError),
        (lambda: ex.Param.integer("a", label="A", min=5, max=1), ex.ManifestError),
        (
            lambda: ex.Param.integer("a", label="A", min=1, max=3, default=9),
            ex.ManifestError,
        ),
        (lambda: ex.Param.integer("Bad", label="A"), ex.ManifestError),
        (
            lambda: ex.Param.choice("c", label="C", options=["a"], default="z"),
            ex.ManifestError,
        ),
        (lambda: ex.Param.choice("c", label="C", options=["a", "a"]), ex.ManifestError),
        (lambda: _decl(id="Bad Id"), ex.ManifestError),
        (lambda: _decl(version="1.0"), ex.ManifestError),
        (lambda: _decl(version="1.0.0000000000"), ex.ManifestError),
        (lambda: _decl(kind="nope"), ex.ManifestError),
        (lambda: _decl(outputs=[]), ex.ManifestError),
        (
            lambda: _decl(
                params=[
                    ex.Param.boolean("a", label="A"),
                    ex.Param.boolean("a", label="B"),
                ]
            ),
            ex.ManifestError,
        ),
        (
            lambda: ex.DataGridBlock(
                (ex.GridColumn("a", "A"), ex.GridColumn("b", "B")), (("x",),)
            ),
            ex.BlockError,
        ),
        (
            lambda: ex.DataGridBlock(
                (ex.GridColumn("a", "A", "decimal"),), (("abc",),)
            ),
            ex.BlockError,
        ),
        (
            lambda: ex.DataGridBlock((ex.GridColumn("a", "A", "decimal"),), ((1.5,),)),  # type: ignore[arg-type]
            ex.BlockError,
        ),
        (lambda: ex.SeriesPoint(dt.datetime(2027, 1, 1), Decimal(1)), ex.BlockError),
        (lambda: ex.SeriesPoint(T0, 1.0), ex.BlockError),  # type: ignore[arg-type]
        (
            lambda: ex.OverlaySeries(
                "s", (ex.SeriesPoint(T1, 1), ex.SeriesPoint(T1, 2))
            ),
            ex.BlockError,
        ),
        (lambda: ex.ChartOverlayBlock(INFY), ex.BlockError),
        (
            lambda: ex.BasketLeg(INFY, "buy", Decimal(0), ex.OrderType.market()),
            ex.BlockError,
        ),
        (
            lambda: ex.BasketLeg(INFY, "hold", Decimal(1), ex.OrderType.market()),
            ex.BlockError,
        ),  # type: ignore[arg-type]
        (
            lambda: ex.OrderBasketProposal(
                "x",
                "T",
                (
                    ex.BasketLeg(
                        ex.Instrument("NSE", "RELIANCE"),
                        "buy",
                        Decimal(1),
                        ex.OrderType.market(),
                    ),
                    ex.BasketLeg(
                        ex.Instrument("NSE", "RELIANCE-EQ"),
                        "buy",
                        Decimal(2),
                        ex.OrderType.market(),
                    ),
                ),
            ),
            ex.BlockError,
        ),
    ],
)
def test_negatives(build: Callable[[], object], exc: type[Exception]) -> None:
    with pytest.raises(exc):
        build()


def test_same_symbol_opposite_sides_allowed() -> None:
    ex.OrderBasketProposal(
        "x",
        "T",
        (
            ex.BasketLeg(
                ex.Instrument("NSE", "RELIANCE"),
                "buy",
                Decimal(1),
                ex.OrderType.market(),
            ),
            ex.BasketLeg(
                ex.Instrument("NSE", "RELIANCE-EQ"),
                "sell",
                Decimal(2),
                ex.OrderType.market(),
            ),
        ),
    )


def test_duplicate_extension_id_raises() -> None:
    _decl()(lambda ctx: [])
    with pytest.raises(ex.ManifestError):
        _decl()(lambda ctx: [])


def test_run_negatives() -> None:
    @_decl(
        params=[
            ex.Param.integer("n", label="N", required=True, min=0, max=9),
            ex.Param.decimal("d", label="D"),
        ]
    )
    def fn(ctx: ex.ExtensionContext) -> list[Any]:
        return [ex.DataGridBlock((ex.GridColumn("a", "A"),), (("x",),))]

    with pytest.raises(ex.ParamError, match="missing"):
        ex.run_extension("neg", {}, {})
    with pytest.raises(ex.ParamError, match="unknown"):
        ex.run_extension("neg", {"n": 1, "zzz": 1}, {})
    with pytest.raises(ex.ParamError):
        ex.run_extension("neg", {"n": True}, {})
    with pytest.raises(ex.ParamError):
        ex.run_extension("neg", {"n": 1.0}, {})
    with pytest.raises(ex.ParamError):
        ex.run_extension("neg", {"n": 10}, {})
    with pytest.raises(ex.ParamError):
        ex.run_extension("neg", {"n": 1, "d": 1.5}, {})
    with pytest.raises(ex.ParamError):
        ex.run_extension("neg", {"n": 1, "d": 2}, {})
    with pytest.raises(ex.BlockError, match="not declared"):
        ex.run_extension("neg", {"n": 1}, {})
    with pytest.raises(ex.UnknownExtensionError):
        ex.run_extension("nope", {}, {})


def test_basket_extension_id_must_match() -> None:
    @_decl(outputs=["action_proposal"])
    def fn(ctx: ex.ExtensionContext) -> list[ex.ArtifactBlock]:
        return [ex.ActionProposalBlock(basket("other"))]

    with pytest.raises(ex.BlockError, match="extension_id"):
        ex.run_extension("neg", {}, {})


def test_table_reads_arrow_ipc_input(tmp_path: Path) -> None:
    path = tmp_path / "bars.arrow"
    table = pa.table(
        {"close": pa.array([Decimal("1.50"), Decimal("2.25")], pa.decimal128(38, 8))}
    )
    with pa.OSFile(str(path), "wb") as sink, pa.ipc.new_file(sink, table.schema) as w:
        w.write_table(table)

    @_decl()
    def fn(ctx: ex.ExtensionContext) -> list[ex.ArtifactBlock]:
        t = ctx.table("bars")
        total = sum((v.as_py() for v in t["close"]), Decimal(0))
        with pytest.raises(KeyError):
            ctx.table("missing")
        return [ex.MetricStripBlock((ex.Metric("sum", total),))]

    (wire,) = ex.run_extension("neg", {}, {"bars": str(path)})
    assert wire["metrics"][0]["value"] == "3.75000000"
