#!/usr/bin/env python3
"""Generate the ``python/tantra/client`` models, ops and resource namespaces from ``openapi.v2.json``.

Object schemas become ``TypedDict`` (``total=False``), string enums become ``Literal``
aliases, ``$ref`` maps to the schema name and anything complex maps to ``Any``.
Operations under ``paths`` become deterministic ``OperationSpec`` constants and tables
pinned to ``OPENAPI_SHA256``. ``_resources.py`` holds one sync and one async namespace
class per OpenAPI tag (a typed method per non-websocket operation) plus the typed
``SyncNamespaces``/``AsyncNamespaces`` mixins that ``Client``/``AsyncClient`` inherit.

Usage::

    python3 scripts/gen_client_models.py          # (re)generate
    python3 scripts/gen_client_models.py --check  # exit 1 if any generated file is stale
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import keyword
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = (
    ROOT.parent / "tantra-runtime/crates/tantra-runtime-server/schema/openapi.v2.json"
)
OUT = ROOT / "python/tantra/client/_models.py"
OPS_OUT = ROOT / "python/tantra/client/_ops.py"
RES_OUT = ROOT / "python/tantra/client/_resources.py"
CLIENT_INIT = ROOT / "python/tantra/client/__init__.py"

_HTTP_METHODS = {"get", "post", "put", "patch", "delete", "head", "options", "trace"}

_SCALARS = {
    "string": "str",
    "integer": "int",
    "number": "Decimal",
    "boolean": "bool",
}


def _ref_name(ref: str) -> str:
    return ref.rsplit("/", 1)[-1]


def _enum_values(schema: dict[str, Any]) -> list[str] | None:
    """Flatten a string enum (``enum`` or ``oneOf`` of single/multi-value string enums)."""
    if schema.get("type") == "string" and isinstance(schema.get("enum"), list):
        return [str(v) for v in schema["enum"]]
    one = schema.get("oneOf")
    if isinstance(one, list) and one:
        vals: list[str] = []
        for sub in one:
            sv = _enum_values(sub) if isinstance(sub, dict) else None
            if sv is None:
                return None
            vals.extend(sv)
        return vals
    return None


def _type(schema: Any, names: set[str]) -> str:
    if not isinstance(schema, dict):
        return "Any"
    if "$ref" in schema:
        n = _ref_name(schema["$ref"])
        return n if n in names else "Any"
    all_of = schema.get("allOf")
    if isinstance(all_of, list) and len(all_of) == 1:
        return _type(all_of[0], names)
    t = schema.get("type")
    if isinstance(t, list):
        non_null = [x for x in t if x != "null"]
        if len(non_null) == 1 and len(t) == 2:
            inner = _type({**schema, "type": non_null[0]}, names)
            return inner if inner == "Any" else f"{inner} | None"
        return "Any"
    if t == "array":
        items = schema.get("items")
        return (
            f"list[{_type(items, names)}]" if isinstance(items, dict) else "list[Any]"
        )
    if t == "string":
        vals = _enum_values(schema)
        if vals:
            return "Literal[" + ", ".join(json.dumps(v) for v in vals) + "]"
        return "str"
    if isinstance(t, str) and t in _SCALARS:
        return _SCALARS[t]
    if t == "object" and not schema.get("properties"):
        return "dict[str, Any]"
    return "Any"


def _emit_object(name: str, schema: dict[str, Any], names: set[str]) -> str:
    props: dict[str, Any] = schema.get("properties") or {}
    doc = (schema.get("description") or "").strip().split("\n")[0].replace('"""', "'''")
    if all(k.isidentifier() and not keyword.iskeyword(k) for k in props):
        lines = [f"class {name}(TypedDict, total=False):"]
        if doc:
            lines.append(f'    """{doc}"""')
            lines.append("")
        for k in sorted(props):
            lines.append(f"    {k}: {_type(props[k], names)}")
        if not props:
            lines.append("    pass")
        return "\n".join(lines)
    items = ", ".join(
        f'"{k}": "{_type(props[k], names)}"'.replace("\\", "\\\\")
        for k in sorted(props)
    )
    return f'{name} = TypedDict("{name}", {{{items}}}, total=False)'


def render(schemas: dict[str, Any]) -> str:
    names = set(schemas)
    aliases: list[str] = []
    objects: list[str] = []
    for name in sorted(schemas):
        s = schemas[name]
        if not isinstance(s, dict):
            continue
        if s.get("type") == "object" and s.get("properties"):
            objects.append(_emit_object(name, s, names))
            continue
        vals = _enum_values(s)
        if vals:
            aliases.append(
                f"{name} = Literal[" + ", ".join(json.dumps(v) for v in vals) + "]"
            )
        elif s.get("type") == "object":
            aliases.append(f"{name} = dict[str, Any]")
        elif s.get("type") == "string":
            aliases.append(f"{name} = str")
        else:
            aliases.append(f"{name} = Any")
    head = (
        '"""Typed request/response models for ``/api/v2``.\n\n'
        "GENERATED by scripts/gen_client_models.py from openapi.v2.json. Do not edit.\n"
        '"""\n\n'
        "# ruff: noqa\n"
        "# fmt: off\n"
        "from __future__ import annotations\n\n"
        "from decimal import Decimal\n"
        "from typing import Any, Literal, TypedDict\n\n"
    )
    return head + "\n".join(aliases) + "\n\n\n" + "\n\n\n".join(objects) + "\n"


def _screaming_snake(op_id: str) -> str:
    s = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1_\2", op_id)
    s = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", s)
    s = re.sub(r"[^A-Za-z0-9]+", "_", s).strip("_").upper()
    if not s or s[0].isdigit():
        s = f"OP_{s}"
    return s


def render_ops(paths: dict[str, Any], openapi_sha256: str) -> str:
    entries: list[tuple[str, str, str]] = []
    for path, item in paths.items():
        if not isinstance(item, dict):
            continue
        for method_key, op_obj in item.items():
            if method_key.lower() not in _HTTP_METHODS or not isinstance(op_obj, dict):
                continue
            method = method_key.upper()
            op_id = str(op_obj.get("operationId") or f"{method_key.lower()}_{path}")
            entries.append((path, method, op_id))
    entries.sort(key=lambda e: (e[0], e[1]))

    seen_ids: set[str] = set()
    seen_consts: set[str] = set()
    const_lines: list[str] = []
    const_names: list[str] = []
    for path, method, op_id in entries:
        if op_id in seen_ids:
            raise ValueError(f"duplicate operationId in OpenAPI schema: {op_id}")
        seen_ids.add(op_id)
        const_name = _screaming_snake(op_id)
        if const_name in seen_consts:
            raise ValueError(
                f"duplicate SCREAMING_SNAKE_CASE operation constant: {const_name}"
            )
        seen_consts.add(const_name)
        const_names.append(const_name)
        const_lines.append(
            f"{const_name}: OperationSpec = {{"
            f'"id": {json.dumps(op_id)}, '
            f'"method": {json.dumps(method)}, '
            f'"path": {json.dumps(path)}'
            f"}}"
        )

    tuple_items = "\n".join(f"    {name}," for name in const_names)
    return (
        '"""Generated operation table for ``/api/v2``.\n\n'
        "GENERATED by scripts/gen_client_models.py from openapi.v2.json. Do not edit.\n"
        '"""\n\n'
        "# ruff: noqa\n"
        "# fmt: off\n"
        "from __future__ import annotations\n\n"
        "from typing import TypedDict\n\n"
        f"OPENAPI_SHA256: str = {json.dumps(openapi_sha256)}\n\n\n"
        "class OperationSpec(TypedDict):\n"
        "    id: str\n"
        "    method: str\n"
        "    path: str\n\n\n"
        + "\n".join(const_lines)
        + "\n\n"
        + "OPERATIONS: tuple[OperationSpec, ...] = (\n"
        + (f"{tuple_items}\n" if tuple_items else "")
        + ")\n\n"
        + 'OPS: dict[str, OperationSpec] = {op["id"]: op for op in OPERATIONS}\n'
    )


def _snake(name: str) -> str:
    s = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1_\2", name)
    s = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", s)
    s = re.sub(r"[^A-Za-z0-9]+", "_", s).strip("_").lower()
    if not s or s[0].isdigit():
        s = f"op_{s}"
    return s


def _ident(name: str, reserved: frozenset[str] = frozenset()) -> str:
    s = _snake(name) if not name.isidentifier() else name
    while keyword.iskeyword(s) or s in reserved or s.startswith("__"):
        s += "_"
    return s


def _pascal(tag: str) -> str:
    return "".join(p[:1].upper() + p[1:] for p in re.split(r"[^A-Za-z0-9]+", tag) if p)


def _client_method_names() -> set[str]:
    """Names defined on the hand-written ``Client`` (namespaces must not shadow them)."""
    tree = ast.parse(CLIENT_INIT.read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.ClassDef) and node.name == "Client":
            return {
                n.name
                for n in node.body
                if isinstance(n, ast.FunctionDef | ast.AsyncFunctionDef)
            }
    return set()


def _response_type(op: dict[str, Any], names: set[str]) -> tuple[str, bool]:
    """(python type, has_json_payload) of the 200/201 response payload."""
    for code in ("200", "201"):
        resp = (op.get("responses") or {}).get(code)
        if not isinstance(resp, dict):
            continue
        content = (resp.get("content") or {}).get("application/json")
        if not isinstance(content, dict):
            continue
        data = ((content.get("schema") or {}).get("properties") or {}).get("data")
        if not isinstance(data, dict):
            return "Any", True
        alts = [
            a
            for a in (data.get("anyOf") or [data])
            if not (isinstance(a, dict) and a.get("type") == "null")
        ]
        if len(alts) == 1 and isinstance(alts[0], dict):
            t = _type(alts[0], names)
            t = t.removesuffix(" | None")
            return t, True
        return "Any", True
    return "None", False


def _request_type(op: dict[str, Any], names: set[str]) -> str | None:
    rb = op.get("requestBody")
    if not isinstance(rb, dict):
        return None
    schema = ((rb.get("content") or {}).get("application/json") or {}).get("schema")
    if not isinstance(schema, dict):
        return None
    if "$ref" in schema:
        return _type(schema, names)
    title = schema.get("title")
    if isinstance(title, str) and title in names:
        return title
    return "dict[str, Any]"


def _doc(text: str) -> str:
    return text.replace('"""', "\x27\x27\x27").replace("\\", "/").replace("\n", " ")


def render_resources(
    paths: dict[str, Any],
    schemas: dict[str, Any],
    openapi_sha256: str,
    client_methods: set[str],
) -> str:
    names = set(schemas)
    by_tag: dict[str, list[dict[str, Any]]] = {}
    for path in sorted(paths):
        item = paths[path]
        if not isinstance(item, dict):
            continue
        for method_key in sorted(item):
            op = item[method_key]
            if method_key.lower() not in _HTTP_METHODS or not isinstance(op, dict):
                continue
            if "x-tantra-transport" in op:
                continue
            ret, has_json = _response_type(op, names)
            if not has_json:
                raise ValueError(f"no JSON response for {op.get('operationId')}")
            tags = op.get("tags") or []
            if len(tags) != 1:
                raise ValueError(f"needs exactly one tag: {op.get('operationId')}")
            op_id = str(op["operationId"])
            params = [p for p in op.get("parameters") or [] if isinstance(p, dict)]
            body_t = _request_type(op, names)
            path_vars: dict[str, str] = {}
            for p in params:
                if p.get("in") == "path":
                    path_vars[str(p["name"])] = _ident(
                        str(p["name"]), frozenset({"self", "body"})
                    )
            args = [f"{ident}: str" for ident in path_vars.values()]
            queries: list[tuple[str, str]] = []
            seen = set(path_vars.values()) | {"self", "body"}
            for p in params:
                if p.get("in") == "query":
                    ident = _ident(str(p["name"]), frozenset(seen))
                    seen.add(ident)
                    queries.append((str(p["name"]), ident))
            kw = [f"{i}: str | int | bool | None = None" for _, i in queries]
            if body_t is not None:
                kw.insert(0, f"body: {body_t}")
            sig = ", ".join(["self", *args] + (["*", *kw] if kw else []))
            url = path
            for orig, ident in path_vars.items():
                url = url.replace("{" + orig + "}", "{_seg(" + ident + ")}")
            url_expr = ("f" if path_vars else "") + json.dumps(url)
            call = [json.dumps(method_key.upper()), url_expr]
            if queries:
                q = ", ".join(f"{json.dumps(o)}: _q({i})" for o, i in queries)
                call.append(f"query={{{q}}}")
            if body_t is not None:
                call.append("body=body")
            by_tag.setdefault(str(tags[0]), []).append(
                {
                    "op_id": op_id,
                    "name": _ident(_snake(op_id)),
                    "sig": sig,
                    "ret": ret,
                    "call": ", ".join(call),
                    "body": body_t is not None,
                    "summary": _doc(str(op.get("summary") or op_id)),
                    "method": method_key.upper(),
                    "path": path,
                }
            )

    used = " ".join(o["ret"] + " " + o["sig"] for ops in by_tag.values() for o in ops)
    imports = sorted(set(re.findall(r"[A-Za-z_]\w*", used)) & names)

    out: list[str] = []
    attrs: list[tuple[str, str, str]] = []
    methods_table: list[tuple[str, str, str]] = []
    for tag in sorted(by_tag):
        ops = by_tag[tag]
        seen_names: set[str] = set()
        for o in ops:
            if o["name"] in seen_names:
                raise ValueError(f"duplicate method {o['name']} in tag {tag}")
            seen_names.add(o["name"])
        base = _pascal(tag)
        attr = _snake(tag)
        if attr in client_methods or keyword.iskeyword(attr):
            attr += "_api"
        if any(a == attr or c == f"{base}Api" for a, c, _ in attrs):
            raise ValueError(
                f"tag {tag!r} collides with another tag on {attr}/{base}Api"
            )
        attrs.append((attr, f"{base}Api", f"Async{base}Api"))
        for is_async in (False, True):
            cls = f"Async{base}Api" if is_async else f"{base}Api"
            tp = "AsyncTransport" if is_async else "Transport"
            out.append(
                f"class {cls}:\n"
                f'    """{"Async " if is_async else ""}operations tagged ``{tag}``."""\n\n'
                f"    def __init__(self, transport: {tp}) -> None:\n"
                f"        self._t = transport\n"
            )
            for o in ops:
                kw_ = "async def" if is_async else "def"
                aw = "await " if is_async else ""
                lines = [
                    f"    {kw_} {o['name']}({o['sig']}) -> {o['ret']}:",
                    f'        """{o["method"]} {o["path"]}: {o["summary"]}"""',
                ]
                if o["body"]:
                    lines.append('        _no_floats("body", body)')
                req = f"{aw}self._t.request({o['call']})"
                if o["ret"] == "None":
                    lines.append(f"        {req}")
                else:
                    lines.append(f"        r: {o['ret']} = {req}")
                    lines.append("        return r")
                out.append("\n".join(lines) + "\n")
                if not is_async:
                    methods_table.append((o["op_id"], attr, o["name"]))
    sync_ns = [
        "class SyncNamespaces:",
        '    """Typed per-tag namespaces; mixed into ``Client``."""',
        "",
    ]
    async_ns = [
        "class AsyncNamespaces:",
        '    """Typed per-tag async namespaces; mixed into ``AsyncClient``."""',
        "",
    ]
    for a, sc, ac in attrs:
        sync_ns.append(f"    {a}: {sc}")
        async_ns.append(f"    {a}: {ac}")
    sync_ns += ["", "    def _attach(self, transport: Transport) -> None:"]
    async_ns += ["", "    def _attach(self, transport: AsyncTransport) -> None:"]
    for a, sc, ac in attrs:
        sync_ns.append(f"        self.{a} = {sc}(transport)")
        async_ns.append(f"        self.{a} = {ac}(transport)")
    table = "\n".join(
        f"    ({json.dumps(o)}, {json.dumps(a)}, {json.dumps(m)}),"
        for o, a, m in methods_table
    )
    resource_attrs = "\n".join(
        f"    ({json.dumps(a)}, {json.dumps(sc)})," for a, sc, _ in attrs
    )
    head = (
        '"""Generated per-tag namespaces for ``/api/v2``.\n\n'
        "GENERATED by scripts/gen_client_models.py from openapi.v2.json. Do not edit.\n"
        '"""\n\n'
        "# ruff: noqa\n"
        "# fmt: off\n"
        "from __future__ import annotations\n\n"
        "from decimal import Decimal\n"
        "from typing import Any, Literal\n\n"
        "from ._common import AsyncTransport, no_floats as _no_floats, query_value as _q, seg as _seg\n"
        "from ._http import Transport\n"
        + (f"from ._models import {', '.join(imports)}\n" if imports else "")
        + f"\nOPENAPI_SHA256: str = {json.dumps(openapi_sha256)}\n\n\n"
    )
    return (
        head
        + "\n\n".join(out)
        + "\n\n"
        + "\n".join(sync_ns)
        + "\n\n\n"
        + "\n".join(async_ns)
        + "\n\n\n"
        + "RESOURCE_ATTRS: tuple[tuple[str, str], ...] = (\n"
        + resource_attrs
        + "\n)\n\n"
        + "# (operationId, namespace attribute, method name) for every generated operation.\n"
        + "METHODS: tuple[tuple[str, str, str], ...] = (\n"
        + table
        + "\n)\n"
    )


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument(
        "--check",
        action="store_true",
        help="exit 1 if _models.py or _ops.py is missing or stale",
    )
    ap.add_argument("--schema", type=Path, default=SCHEMA)
    args = ap.parse_args(argv)
    if not args.schema.is_file():
        print(f"schema artifact absent: {args.schema}", file=sys.stderr)
        return 0 if args.check else 2
    raw_bytes = args.schema.read_bytes()
    openapi_sha256 = hashlib.sha256(raw_bytes).hexdigest()
    doc = json.loads(raw_bytes.decode("utf-8"))
    models_text = render(doc["components"]["schemas"])
    ops_text = render_ops(doc.get("paths") or {}, openapi_sha256)
    res_text = render_resources(
        doc.get("paths") or {},
        doc["components"]["schemas"],
        openapi_sha256,
        _client_method_names() | {"http", "from_config", "aclose", "stream", "acp"},
    )
    targets = ((OUT, models_text), (OPS_OUT, ops_text), (RES_OUT, res_text))
    if args.check:
        stale = False
        for out_path, expected in targets:
            if (
                not out_path.is_file()
                or out_path.read_text(encoding="utf-8") != expected
            ):
                print(
                    f"{out_path} is stale; run scripts/gen_client_models.py",
                    file=sys.stderr,
                )
                stale = True
        return 1 if stale else 0
    for out_path, expected in targets:
        out_path.write_text(expected, encoding="utf-8")
        print(f"wrote {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
