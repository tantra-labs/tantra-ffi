"""Stdio research worker: `python -m tantra.worker --script PATH`.

Protocol contract for tantra-runtime's supervised `ResearchWorker` (runtime 0083).

Loads the script (which registers its `@tantra.extension`s), then serves
newline-delimited JSON on stdin/stdout. One request per line (max 4 MiB; an
oversize line gets an error response and is skipped); exactly one response
line per request, flushed. Logs and tracebacks go to stderr only. While
running, fd 1 and `sys.stdout` are redirected to stderr (protocol frames use a
private dup of the original fd 1), so user `print`, `sys.__stdout__` or
`os.write(1, ...)` cannot corrupt the protocol. `SystemExit`/`KeyboardInterrupt`
raised by user code during `run` become `extension_failed`; the worker keeps serving. Responses use `json.dumps(separators=(",", ":"), sort_keys=True)`.

Requests::

    {"id": str, "op": "describe"}
    {"id": str, "op": "run", "extension_id": str,
     "params": {...}, "inputs": {name: "/abs/path.arrow" | ".feather"}}
    {"id": str, "op": "shutdown"}

Responses::

    {"id", "ok": true, "manifests": [ExtensionManifest, ...]}   # describe
    {"id", "ok": true, "blocks": [ArtifactBlock, ...]}          # run
    {"id", "ok": true}                                          # shutdown; exit 0
    {"id": <id or null>, "ok": false,
     "error": {"kind": K, "message": str}}

`K` is one of `bad_request`, `unknown_extension`, `invalid_params`,
`invalid_output`, `extension_failed` (exception type and message only).
JSON numbers with a fraction or exponent (and NaN/Infinity) anywhere in a
request are refused at parse time as `bad_request`; decimals travel as strings.
Input paths must be absolute and end in `.arrow` or `.feather`, else
`bad_request`. Exit codes: 0 on shutdown or EOF; 2 if the script fails to
import or the arguments are bad.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import sys
import traceback
from collections.abc import Sequence
from typing import IO, Any, NoReturn

from tantra import extensions
from tantra.extensions import (
    BlockError,
    ExtensionError,
    ParamError,
    UnknownExtensionError,
)

MAX_LINE_BYTES = 4 * 1024 * 1024


class _BadRequest(Exception):
    pass


def _no_float(text: str) -> NoReturn:
    raise ValueError(f"floats are not allowed in requests: {text}")


def _dumps(obj: dict[str, Any]) -> str:
    return json.dumps(obj, separators=(",", ":"), sort_keys=True)


def _err(rid: str | None, kind: str, message: str) -> dict[str, Any]:
    return {"id": rid, "ok": False, "error": {"kind": kind, "message": message}}


def _load_script(path: str) -> None:
    spec = importlib.util.spec_from_file_location("tantra_user_script", path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load script {path!r}")
    module = importlib.util.module_from_spec(spec)
    sys.modules["tantra_user_script"] = module
    spec.loader.exec_module(module)


def _read_line(stream: IO[bytes]) -> bytes | None:
    """Next line, `b""` for an oversize line (skipped), `None` at EOF."""
    line = stream.readline(MAX_LINE_BYTES + 1)
    if not line:
        return None
    if len(line) > MAX_LINE_BYTES:
        while line and not line.endswith(b"\n"):
            line = stream.readline(MAX_LINE_BYTES + 1)
        return b""
    return line


def _validate_inputs(raw: object) -> dict[str, str]:
    if not isinstance(raw, dict):
        raise _BadRequest("inputs must be an object")
    out: dict[str, str] = {}
    for name, path in raw.items():
        if not isinstance(path, str) or not os.path.isabs(path):
            raise _BadRequest(f"input {name!r} must be an absolute path")
        if not path.endswith((".arrow", ".feather")):
            raise _BadRequest(f"input {name!r} must end in .arrow or .feather")
        out[name] = path
    return out


def _handle(req: object) -> tuple[dict[str, Any], bool]:
    """Return (response, shutdown?)."""
    if not isinstance(req, dict):
        return _err(None, "bad_request", "request must be an object"), False
    rid = req.get("id")
    if not isinstance(rid, str):
        return _err(None, "bad_request", "id must be a string"), False
    op = req.get("op")
    if op == "describe":
        return {
            "id": rid,
            "ok": True,
            "manifests": [m.to_wire() for m in extensions.manifests()],
        }, False
    if op == "shutdown":
        return {"id": rid, "ok": True}, True
    if op != "run":
        return _err(rid, "bad_request", f"unknown op {op!r}"), False
    ext_id = req.get("extension_id")
    params = req.get("params", {})
    if not isinstance(ext_id, str):
        return _err(rid, "bad_request", "extension_id must be a string"), False
    if not isinstance(params, dict):
        return _err(rid, "bad_request", "params must be an object"), False
    try:
        inputs = _validate_inputs(req.get("inputs", {}))
    except _BadRequest as e:
        return _err(rid, "bad_request", str(e)), False
    try:
        blocks = extensions.run_extension(ext_id, params, inputs)
    except UnknownExtensionError as e:
        return _err(rid, "unknown_extension", str(e)), False
    except ParamError as e:
        return _err(rid, "invalid_params", str(e)), False
    except BlockError as e:
        return _err(rid, "invalid_output", str(e)), False
    except BaseException as e:  # noqa: BLE001 - user code boundary (incl. SystemExit)
        # One response per request, always: SystemExit / KeyboardInterrupt raised by
        # user code become `extension_failed`; the worker keeps serving.
        traceback.print_exc(file=sys.stderr)
        kind = "invalid_output" if isinstance(e, ExtensionError) else "extension_failed"
        return _err(rid, kind, f"{type(e).__name__}: {e}"), False
    return {"id": rid, "ok": True, "blocks": blocks}, False


def serve(stdin: IO[bytes], stdout: IO[str]) -> int:
    """Serve requests until shutdown (0) or EOF (0)."""
    while True:
        line = _read_line(stdin)
        if line is None:
            return 0
        if line == b"":
            resp = _err(None, "bad_request", f"request exceeds {MAX_LINE_BYTES} bytes")
            shutdown = False
        elif not line.strip():
            continue
        else:
            try:
                req = json.loads(line, parse_float=_no_float, parse_constant=_no_float)
            except (ValueError, RecursionError) as e:
                resp, shutdown = _err(None, "bad_request", f"invalid JSON: {e}"), False
            else:
                resp, shutdown = _handle(req)
        stdout.write(_dumps(resp) + "\n")
        stdout.flush()
        if shutdown:
            return 0


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint."""
    parser = argparse.ArgumentParser(prog="python -m tantra.worker")
    parser.add_argument("--script", required=True, help="user script path")
    args = parser.parse_args(argv)
    # Keep a private dup of fd 1 for protocol frames, then point fd 1 (and
    # sys.stdout) at stderr so user `print`, `sys.__stdout__` or `os.write(1, ...)`
    # cannot corrupt the protocol stream.
    sys.stdout.flush()
    proto_out = os.fdopen(os.dup(1), "w", encoding="utf-8")
    os.dup2(2, 1)
    sys.stdout = sys.stderr
    try:
        _load_script(args.script)
    except BaseException as e:  # noqa: BLE001 - any import failure is fatal
        traceback.print_exc(file=sys.stderr)
        print(
            f"tantra.worker: failed to load script: {type(e).__name__}: {e}",
            file=sys.stderr,
        )
        return 2
    return serve(sys.stdin.buffer, proto_out)


if __name__ == "__main__":
    sys.exit(main())
