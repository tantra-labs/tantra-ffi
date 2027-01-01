"""`@extension` decorator, process-wide registry, context and runner."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, TypeVar

from tantra.extensions._blocks import BLOCK_TYPES, ActionProposalBlock, ArtifactBlock
from tantra.extensions._errors import (
    BlockError,
    ManifestError,
    ParamError,
    UnknownExtensionError,
)
from tantra.extensions._manifest import (
    ArtifactBlockKind,
    ExtensionKind,
    ExtensionManifest,
    Param,
)


@dataclass(frozen=True, slots=True)
class ExtensionContext:
    """Per-run context handed to the extension function."""

    extension_id: str
    params: Mapping[str, object]
    inputs: Mapping[str, str] = field(default_factory=dict)

    def table(self, name: str) -> Any:
        """Read a named input Arrow IPC file read-only via a memory map."""
        try:
            path = self.inputs[name]
        except KeyError:
            raise KeyError(f"unknown input table {name!r}") from None
        import pyarrow as pa  # type: ignore[import-untyped]
        import pyarrow.ipc  # type: ignore[import-untyped]

        source = pa.memory_map(path, "r")
        return pyarrow.ipc.open_file(source).read_all()


ExtensionFn = Callable[[ExtensionContext], Sequence[ArtifactBlock]]
_F = TypeVar("_F", bound=ExtensionFn)
_REGISTRY: dict[str, tuple[ExtensionManifest, ExtensionFn]] = {}


def extension(
    *,
    id: str,
    version: str,
    kind: ExtensionKind,
    title: str,
    outputs: Sequence[ArtifactBlockKind],
    description: str | None = None,
    params: Sequence[Param] = (),
) -> Callable[[_F], _F]:
    """Declare and register an extension; sets `fn.manifest`."""
    manifest = ExtensionManifest(
        id=id,
        version=version,
        kind=kind,
        title=title,
        outputs=tuple(outputs),
        description=description,
        params=tuple(params),
    )

    def deco(fn: _F) -> _F:
        if manifest.id in _REGISTRY:
            raise ManifestError(f"duplicate extension id {manifest.id!r}")
        _REGISTRY[manifest.id] = (manifest, fn)
        fn.manifest = manifest  # type: ignore[attr-defined]
        return fn

    return deco


def manifests() -> list[ExtensionManifest]:
    """All registered manifests, sorted by id."""
    return [m for _, (m, _f) in sorted(_REGISTRY.items())]


def get(extension_id: str) -> ExtensionManifest:
    """Manifest for `extension_id` or `UnknownExtensionError`."""
    try:
        return _REGISTRY[extension_id][0]
    except KeyError:
        raise UnknownExtensionError(f"unknown extension {extension_id!r}") from None


def _reset_registry() -> None:
    """Clear the registry (test helper)."""
    _REGISTRY.clear()


def run_extension(
    extension_id: str,
    params_wire: Mapping[str, Any],
    inputs: Mapping[str, str],
) -> list[dict[str, Any]]:
    """Validate params, run the extension, validate and serialise its blocks."""
    get(extension_id)
    manifest, fn = _REGISTRY[extension_id]
    specs = {p.key: p for p in manifest.params}
    unknown = sorted(set(params_wire) - set(specs))
    if unknown:
        raise ParamError(f"unknown params {unknown}")
    typed: dict[str, object] = {}
    for key, spec in specs.items():
        if key in params_wire and params_wire[key] is not None:
            typed[key] = spec.coerce(params_wire[key])
        elif spec.default is not None:
            typed[key] = spec.default
        elif spec.required:
            raise ParamError(f"missing required param {key!r}")
    ctx = ExtensionContext(extension_id, typed, dict(inputs))
    result = fn(ctx)
    if isinstance(result, (str, bytes)) or not isinstance(result, Sequence):
        raise BlockError("extension must return a sequence of blocks")
    out: list[dict[str, Any]] = []
    for block in result:
        if not isinstance(block, BLOCK_TYPES):
            raise BlockError(f"not an artifact block: {type(block).__name__}")
        if block.KIND not in manifest.outputs:
            raise BlockError(f"block kind {block.KIND!r} not declared in outputs")
        if (
            isinstance(block, ActionProposalBlock)
            and block.basket.extension_id != extension_id
        ):
            raise BlockError("basket extension_id must match the running extension")
        out.append(block.to_wire())
    return out
