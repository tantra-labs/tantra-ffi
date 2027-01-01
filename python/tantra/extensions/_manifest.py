"""`Param` declarations and the validated `ExtensionManifest`."""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date as Date
from decimal import Decimal
from typing import Any, Literal, get_args

from tantra.extensions._errors import ExtensionError, ManifestError, ParamError
from tantra.extensions._types import (
    Instrument,
    check_text,
    dec_str,
    opt_text,
    parse_date,
    parse_decimal_str,
    to_decimal,
    to_int,
)

ExtensionKind = Literal[
    "screener", "study", "allocator", "deployment_policy", "strategy"
]
ArtifactBlockKind = Literal[
    "data_grid", "chart_overlay", "metric_strip", "action_proposal"
]
ParamKind = Literal[
    "integer", "decimal", "boolean", "choice", "text", "instrument", "universe", "date"
]

_ID_RE = re.compile(r"^[a-z][a-z0-9_.-]{0,63}$")
_KEY_RE = re.compile(r"^[a-z][a-z0-9_]{0,63}$")
_VER_RE = re.compile(r"^[0-9]{1,9}\.[0-9]{1,9}\.[0-9]{1,9}$")


def check_key(what: str, key: object, exc: type[ExtensionError] = ManifestError) -> str:
    """Validate a `ParamKey` (`[a-z][a-z0-9_]{0,63}`)."""
    if not isinstance(key, str) or not _KEY_RE.fullmatch(key):
        raise exc(f"{what} {key!r} must match [a-z][a-z0-9_]{{0,63}}")
    return key


def check_ext_id(value: object, exc: type[ExtensionError] = ManifestError) -> str:
    """Validate an `ExtensionId`."""
    if not isinstance(value, str) or not _ID_RE.fullmatch(value):
        raise exc(f"extension id {value!r} must match [a-z][a-z0-9_.-]{{0,63}}")
    return value


@dataclass(frozen=True, slots=True)
class Param:
    """One parameter form field; build via the classmethod constructors."""

    key: str
    label: str
    kind: ParamKind
    description: str | None = None
    required: bool = False
    min: int | Decimal | None = None
    max: int | Decimal | None = None
    default: object = None
    options: tuple[str, ...] = ()
    max_len: int | None = None

    def __post_init__(self) -> None:
        E = ManifestError
        check_key("param key", self.key)
        check_text("param label", self.label, 1, 128, E)
        opt_text("param description", self.description, 1024, E)
        if not isinstance(self.required, bool):
            raise E("required must be bool")
        k, d = self.kind, self.default
        if k == "integer":
            lo = None if self.min is None else to_int("min", self.min, E)
            hi = None if self.max is None else to_int("max", self.max, E)
            dv = None if d is None else to_int("default", d, E)
            self._bounds(lo, hi, dv)
        elif k == "decimal":
            dlo = None if self.min is None else to_decimal("min", self.min, E)
            dhi = None if self.max is None else to_decimal("max", self.max, E)
            ddv = None if d is None else to_decimal("default", d, E)
            object.__setattr__(self, "min", dlo)
            object.__setattr__(self, "max", dhi)
            object.__setattr__(self, "default", ddv)
            self._bounds(dlo, dhi, ddv)
        elif k == "boolean":
            if d is not None and not isinstance(d, bool):
                raise E("boolean default must be bool")
        elif k == "choice":
            opts = tuple(self.options)
            if not 1 <= len(opts) <= 64 or len(set(opts)) != len(opts):
                raise E("choice options must be 1..=64 and unique")
            for o in opts:
                check_text("choice option", o, 1, 128, E)
            object.__setattr__(self, "options", opts)
            if d is not None and d not in opts:
                raise E(f"choice default {d!r} not in options")
        elif k == "text":
            if not isinstance(self.max_len, int) or isinstance(self.max_len, bool):
                raise E("text max_len must be int")
            if not 1 <= self.max_len <= 4096:
                raise E("text max_len must be 1..=4096")
            if d is not None:
                check_text("text default", d, 0, self.max_len, E)
        elif k == "instrument":
            if d is not None and not isinstance(d, Instrument):
                raise E("instrument default must be Instrument")
        elif k == "universe":
            if d is not None:
                check_text("universe default", d, 1, 128, E)
        elif k == "date":
            if d is not None:
                object.__setattr__(self, "default", parse_date("date default", d, E))
        else:
            raise E(f"unknown param kind {k!r}")
        if k not in ("integer", "decimal") and (
            self.min is not None or self.max is not None
        ):
            raise E(f"{k} params take no min/max")

    def _bounds(self, lo: Any, hi: Any, dv: Any) -> None:
        if lo is not None and hi is not None and lo > hi:
            raise ManifestError("min must be <= max")
        if dv is not None and (
            (lo is not None and dv < lo) or (hi is not None and dv > hi)
        ):
            raise ManifestError("default out of bounds")

    @classmethod
    def integer(
        cls,
        key: str,
        *,
        label: str,
        description: str | None = None,
        required: bool = False,
        min: int | None = None,
        max: int | None = None,
        default: int | None = None,
    ) -> Param:
        """Signed 64-bit integer param."""
        return cls(key, label, "integer", description, required, min, max, default)

    @classmethod
    def decimal(
        cls,
        key: str,
        *,
        label: str,
        description: str | None = None,
        required: bool = False,
        min: Decimal | int | None = None,
        max: Decimal | int | None = None,
        default: Decimal | int | None = None,
    ) -> Param:
        """Exact decimal param (floats rejected)."""
        return cls(key, label, "decimal", description, required, min, max, default)

    @classmethod
    def boolean(
        cls,
        key: str,
        *,
        label: str,
        description: str | None = None,
        required: bool = False,
        default: bool | None = None,
    ) -> Param:
        """Boolean flag param."""
        return cls(key, label, "boolean", description, required, default=default)

    @classmethod
    def choice(
        cls,
        key: str,
        *,
        label: str,
        options: Sequence[str],
        description: str | None = None,
        required: bool = False,
        default: str | None = None,
    ) -> Param:
        """One-of-options param."""
        return cls(
            key,
            label,
            "choice",
            description,
            required,
            default=default,
            options=tuple(options),
        )

    @classmethod
    def text(
        cls,
        key: str,
        *,
        label: str,
        description: str | None = None,
        required: bool = False,
        max_len: int = 256,
        default: str | None = None,
    ) -> Param:
        """Free text param."""
        return cls(
            key, label, "text", description, required, default=default, max_len=max_len
        )

    @classmethod
    def instrument(
        cls,
        key: str,
        *,
        label: str,
        description: str | None = None,
        required: bool = False,
        default: Instrument | None = None,
    ) -> Param:
        """Single instrument param."""
        return cls(key, label, "instrument", description, required, default=default)

    @classmethod
    def universe(
        cls,
        key: str,
        *,
        label: str,
        description: str | None = None,
        required: bool = False,
        default: str | None = None,
    ) -> Param:
        """Named universe param."""
        return cls(key, label, "universe", description, required, default=default)

    @classmethod
    def date(
        cls,
        key: str,
        *,
        label: str,
        description: str | None = None,
        required: bool = False,
        default: Date | str | None = None,
    ) -> Param:
        """Calendar date param."""
        return cls(key, label, "date", description, required, default=default)

    def to_wire(self) -> dict[str, Any]:
        """Core `ParamFieldSpec` JSON shape."""
        t: dict[str, Any] = {"kind": self.kind}
        k = self.kind
        if k in ("integer", "decimal"):
            for name, v in (
                ("min", self.min),
                ("max", self.max),
                ("default", self.default),
            ):
                if v is not None:
                    t[name] = dec_str(v) if isinstance(v, Decimal) else v
        elif k == "choice":
            t["options"] = list(self.options)
            if self.default is not None:
                t["default"] = self.default
        elif k == "text":
            t["max_len"] = self.max_len
            if self.default is not None:
                t["default"] = self.default
        elif self.default is not None:
            d = self.default
            if isinstance(d, Instrument):
                t["default"] = d.to_wire()
            elif isinstance(d, Date):
                t["default"] = d.isoformat()
            else:
                t["default"] = d
        out: dict[str, Any] = {
            "key": self.key,
            "label": self.label,
            "required": self.required,
            "type": t,
        }
        if self.description is not None:
            out["description"] = self.description
        return out

    def coerce(self, value: object) -> object:
        """Validate one wire value and return its typed Python value."""
        E = ParamError
        w = f"param {self.key!r}"
        k = self.kind
        if k == "integer":
            iv = to_int(w, value, E)
            self._range(iv)
            return iv
        if k == "decimal":
            dv = parse_decimal_str(w, value, E)
            self._range(dv)
            return dv
        if k == "boolean":
            if not isinstance(value, bool):
                raise E(f"{w} must be bool")
            return value
        if k == "choice":
            if value not in self.options or not isinstance(value, str):
                raise E(f"{w} must be one of {list(self.options)}")
            return value
        if k == "text":
            return check_text(w, value, 0, self.max_len or 0, E)
        if k == "universe":
            return check_text(w, value, 1, 128, E)
        if k == "date":
            return parse_date(w, value, E)
        try:
            return Instrument.from_wire(value)
        except Exception as e:
            raise E(f"{w}: {e}") from e

    def _range(self, v: int | Decimal) -> None:
        if (self.min is not None and v < self.min) or (
            self.max is not None and v > self.max
        ):
            raise ParamError(f"param {self.key!r} out of bounds")


@dataclass(frozen=True, slots=True)
class ExtensionManifest:
    """Validated extension manifest (mirrors core `ExtensionManifest`)."""

    id: str
    version: str
    kind: ExtensionKind
    title: str
    outputs: tuple[ArtifactBlockKind, ...]
    description: str | None = None
    params: tuple[Param, ...] = ()

    def __post_init__(self) -> None:
        E = ManifestError
        check_ext_id(self.id)
        if not isinstance(self.version, str) or not _VER_RE.fullmatch(self.version):
            raise E(f"version {self.version!r} must be N.N.N (<=9 digits each)")
        if self.kind not in get_args(ExtensionKind):
            raise E(f"unknown extension kind {self.kind!r}")
        check_text("title", self.title, 1, 128, E)
        opt_text("description", self.description, 2048, E)
        outs = tuple(self.outputs)
        if not 1 <= len(outs) <= 8 or len(set(outs)) != len(outs):
            raise E("outputs must be 1..=8 and unique")
        for o in outs:
            if o not in get_args(ArtifactBlockKind):
                raise E(f"unknown output block kind {o!r}")
        object.__setattr__(self, "outputs", outs)
        params = tuple(self.params)
        if len(params) > 64:
            raise E("at most 64 params")
        for p in params:
            if not isinstance(p, Param):
                raise E("params must be Param instances")
        if len({p.key for p in params}) != len(params):
            raise E("duplicate param key")
        object.__setattr__(self, "params", params)

    def to_wire(self) -> dict[str, Any]:
        """Core `ExtensionManifest` JSON shape."""
        out: dict[str, Any] = {
            "id": self.id,
            "version": self.version,
            "kind": self.kind,
            "title": self.title,
            "outputs": list(self.outputs),
            "params": [p.to_wire() for p in self.params],
        }
        if self.description is not None:
            out["description"] = self.description
        return out
