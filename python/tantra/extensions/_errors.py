"""Error hierarchy for the extension SDK."""

from __future__ import annotations


class ExtensionError(Exception):
    """Base class for all extension SDK errors."""


class ManifestError(ExtensionError):
    """Invalid extension manifest or parameter declaration."""


class ParamError(ExtensionError):
    """Invalid or missing run-time parameter value."""


class BlockError(ExtensionError):
    """Invalid artifact block or basket proposal."""


class UnknownExtensionError(ExtensionError):
    """No extension registered under the requested id."""
