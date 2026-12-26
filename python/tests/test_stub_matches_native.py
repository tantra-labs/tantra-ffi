"""Verify ``python/tantra/_tantra.pyi`` matches ``tantra._tantra`` (gap 0004)."""

from __future__ import annotations

import ast
import inspect
from pathlib import Path

import tantra._tantra as _native

STUB_PATH = Path(__file__).resolve().parents[1] / "tantra" / "_tantra.pyi"


def _parse_stub() -> tuple[set[str], dict[str, set[str]]]:
    tree = ast.parse(STUB_PATH.read_text(encoding="utf-8"))
    top: set[str] = set()
    classes: dict[str, set[str]] = {}
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            top.add(node.name)
        elif isinstance(node, ast.ClassDef):
            top.add(node.name)
            attrs: set[str] = set()
            for item in node.body:
                if isinstance(item, ast.FunctionDef):
                    attrs.add(item.name)
                elif isinstance(item, ast.AnnAssign) and isinstance(item.target, ast.Name):
                    attrs.add(item.target.id)
            classes[node.name] = attrs
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            top.add(node.target.id)
    return top, classes


def test_stub_matches_native_module() -> None:
    stub_top, stub_classes = _parse_stub()
    native_top = {
        name for name in dir(_native) if not name.startswith("__") or name == "__version__"
    }
    missing_top = sorted(native_top - stub_top)
    extra_top = sorted(stub_top - native_top)
    assert not missing_top, f"native symbols missing from _tantra.pyi: {missing_top}"
    assert not extra_top, f"extra symbols in _tantra.pyi: {extra_top}"

    for name in sorted(native_top & stub_top):
        obj = getattr(_native, name)
        if inspect.isclass(obj) and not issubclass(obj, BaseException):
            native_attrs = {a for a in dir(obj) if not a.startswith("__")}
            stub_attrs = {a for a in stub_classes.get(name, set()) if not a.startswith("__")}
            missing = sorted(native_attrs - stub_attrs)
            extra = sorted(stub_attrs - native_attrs)
            assert not missing, f"{name} missing from _tantra.pyi: {missing}"
            assert not extra, f"{name} extra in _tantra.pyi: {extra}"
