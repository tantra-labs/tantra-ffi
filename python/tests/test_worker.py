"""`python -m tantra.worker` NDJSON stdio protocol (runtime gap 0083 contract)."""

from __future__ import annotations

import json
import subprocess
import sys
from decimal import Decimal
from pathlib import Path
from typing import Any

import pyarrow as pa

SCRIPT = """
from decimal import Decimal
import tantra
from tantra.extensions import *

@tantra.extension(id="demo", version="1.0.0", kind="study", title="Demo",
                  params=[Param.integer("n", label="N", min=0, max=9, default=1),
                          Param.decimal("d", label="D", default=Decimal("0.5"))],
                  outputs=["metric_strip"])
def demo(ctx):
    print("noise on stdout")
    if ctx.params["n"] == 7:
        raise RuntimeError("boom")
    if "bars" in ctx.inputs:
        return [MetricStripBlock((Metric("rows", ctx.table("bars").num_rows, "integer"),))]
    return [MetricStripBlock((Metric("d", ctx.params["d"]),))]
"""


def run(
    tmp_path: Path, requests: list[Any], script: str = SCRIPT
) -> tuple[subprocess.CompletedProcess[str], list[dict[str, Any]]]:
    p = tmp_path / "script.py"
    p.write_text(script)
    data = "".join(
        (r if isinstance(r, str) else json.dumps(r)) + "\n" for r in requests
    )
    proc = subprocess.run(
        [sys.executable, "-m", "tantra.worker", "--script", str(p)],
        check=False,
        input=data,
        capture_output=True,
        text=True,
        timeout=60,
    )
    return proc, [json.loads(line) for line in proc.stdout.splitlines()]


def err_kind(resp: dict[str, Any]) -> str:
    assert resp["ok"] is False
    return str(resp["error"]["kind"])


def test_describe_run_shutdown(tmp_path: Path) -> None:
    proc, out = run(
        tmp_path,
        [
            {"id": "1", "op": "describe"},
            {"id": "2", "op": "run", "extension_id": "demo", "params": {"d": "2.5"}},
            {"id": "3", "op": "shutdown"},
            {"id": "4", "op": "describe"},
        ],
    )
    assert proc.returncode == 0
    assert len(out) == 3
    assert out[0]["manifests"][0]["id"] == "demo"
    assert out[1] == {
        "id": "2",
        "ok": True,
        "blocks": [
            {
                "kind": "metric_strip",
                "metrics": [{"format": "decimal", "label": "d", "value": "2.5"}],
            }
        ],
    }
    assert out[2] == {"id": "3", "ok": True}
    assert "noise on stdout" in proc.stderr
    assert "noise" not in proc.stdout


def test_eof_exits_zero(tmp_path: Path) -> None:
    proc, out = run(tmp_path, [])
    assert proc.returncode == 0
    assert out == []


def test_error_kinds(tmp_path: Path) -> None:
    proc, out = run(
        tmp_path,
        [
            {"id": "a", "op": "run", "extension_id": "nope"},
            {"id": "b", "op": "run", "extension_id": "demo", "params": {"n": 99}},
            {"id": "c", "op": "run", "extension_id": "demo", "params": {"n": 1.5}},
            '{"id": "d", "op": "run", "extension_id": "demo", "params": {"n": 1e0}}',
            {"id": "e", "op": "run", "extension_id": "demo", "params": {"n": 7}},
            {
                "id": "f",
                "op": "run",
                "extension_id": "demo",
                "inputs": {"bars": "rel/b.arrow"},
            },
            {
                "id": "g",
                "op": "run",
                "extension_id": "demo",
                "inputs": {"bars": "/tmp/b.csv"},
            },
            {"id": "h", "op": "bogus"},
            "not json",
            {"op": "describe"},
            {"id": "z", "op": "run", "extension_id": "demo", "params": {"zz": 1}},
        ],
    )
    assert proc.returncode == 0
    kinds = [err_kind(r) for r in out]
    assert kinds == [
        "unknown_extension",
        "invalid_params",
        "bad_request",  # JSON float refused at parse time (id unrecoverable)
        "bad_request",
        "extension_failed",
        "bad_request",
        "bad_request",
        "bad_request",
        "bad_request",
        "bad_request",
        "invalid_params",
    ]
    assert out[2]["id"] is None
    assert out[4]["error"]["message"] == "RuntimeError: boom"
    assert "Traceback" not in proc.stdout
    assert "Traceback" in proc.stderr


def test_run_reads_arrow_input(tmp_path: Path) -> None:
    path = tmp_path / "bars.arrow"
    table = pa.table(
        {"close": pa.array([Decimal(1), Decimal(2)], pa.decimal128(38, 8))}
    )
    with pa.OSFile(str(path), "wb") as sink, pa.ipc.new_file(sink, table.schema) as w:
        w.write_table(table)
    _, out = run(
        tmp_path,
        [
            {
                "id": "1",
                "op": "run",
                "extension_id": "demo",
                "inputs": {"bars": str(path)},
            }
        ],
    )
    assert out[0]["ok"] is True
    assert out[0]["blocks"][0]["metrics"][0]["value"] == "2"


def test_oversize_line_skipped(tmp_path: Path) -> None:
    big = '{"id":"x","op":"describe","pad":"' + "a" * (4 * 1024 * 1024 + 10) + '"}'
    _, out = run(tmp_path, [big, {"id": "after", "op": "describe"}])
    assert err_kind(out[0]) == "bad_request"
    assert out[0]["id"] is None
    assert out[1]["id"] == "after"
    assert out[1]["ok"] is True


def test_broken_script_exits_2(tmp_path: Path) -> None:
    proc, out = run(
        tmp_path, [{"id": "1", "op": "describe"}], script="raise ValueError('bad')\n"
    )
    assert proc.returncode == 2
    assert out == []
    assert "failed to load script" in proc.stderr


HOSTILE_SCRIPT = """
import os
import sys
import tantra
from tantra.extensions import *

@tantra.extension(id="hostile", version="1.0.0", kind="study", title="Hostile",
                  params=[Param.integer("n", label="N", min=0, max=9, default=0)],
                  outputs=["metric_strip"])
def hostile(ctx):
    os.write(1, b"raw fd1 noise\\n")
    sys.__stdout__.write("dunder stdout noise\\n")
    sys.__stdout__.flush()
    if ctx.params["n"] == 1:
        raise SystemExit(0)
    if ctx.params["n"] == 2:
        raise KeyboardInterrupt
    return [MetricStripBlock((Metric("n", ctx.params["n"], "integer"),))]
"""


def test_user_code_cannot_corrupt_or_end_the_protocol(tmp_path: Path) -> None:
    proc, out = run(
        tmp_path,
        [
            {"id": "a", "op": "run", "extension_id": "hostile", "params": {"n": 1}},
            {"id": "b", "op": "run", "extension_id": "hostile", "params": {"n": 2}},
            {"id": "c", "op": "run", "extension_id": "hostile", "params": {}},
            {"id": "d", "op": "shutdown"},
        ],
        script=HOSTILE_SCRIPT,
    )
    assert proc.returncode == 0
    assert [r["id"] for r in out] == ["a", "b", "c", "d"]
    assert err_kind(out[0]) == "extension_failed"
    assert "SystemExit" in out[0]["error"]["message"]
    assert err_kind(out[1]) == "extension_failed"
    assert "KeyboardInterrupt" in out[1]["error"]["message"]
    assert out[2]["ok"] is True
    assert "raw fd1 noise" in proc.stderr
    assert "dunder stdout noise" in proc.stderr


def test_trailing_newline_decimal_param_rejected(tmp_path: Path) -> None:
    _, out = run(
        tmp_path,
        [{"id": "1", "op": "run", "extension_id": "demo", "params": {"d": "1.5\n"}}],
    )
    assert err_kind(out[0]) == "invalid_params"
