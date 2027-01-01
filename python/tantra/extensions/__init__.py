"""Pure-Python extension SDK: `@tantra.extension`, params and artifact blocks.

Zero floats: decimals are `decimal.Decimal` and travel as strings.
"""

from tantra.extensions._blocks import (
    ActionProposalBlock,
    ArtifactBlock,
    BasketLeg,
    ChartMarker,
    ChartOverlayBlock,
    DataGridBlock,
    GridColumn,
    Metric,
    MetricStripBlock,
    OrderBasketProposal,
    OrderType,
    OverlaySeries,
    SeriesPoint,
)
from tantra.extensions._errors import (
    BlockError,
    ExtensionError,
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
from tantra.extensions._registry import (
    ExtensionContext,
    extension,
    get,
    manifests,
    run_extension,
)
from tantra.extensions._types import Instrument

__all__ = [
    "ActionProposalBlock",
    "ArtifactBlock",
    "ArtifactBlockKind",
    "BasketLeg",
    "BlockError",
    "ChartMarker",
    "ChartOverlayBlock",
    "DataGridBlock",
    "ExtensionContext",
    "ExtensionError",
    "ExtensionKind",
    "ExtensionManifest",
    "GridColumn",
    "Instrument",
    "ManifestError",
    "Metric",
    "MetricStripBlock",
    "OrderBasketProposal",
    "OrderType",
    "OverlaySeries",
    "Param",
    "ParamError",
    "SeriesPoint",
    "UnknownExtensionError",
    "extension",
    "get",
    "manifests",
    "run_extension",
]
