"""Bridge between the ``pycps_build`` builder contract and SysML FMU parts.

A concrete producer builder registers itself with ``pycps_build`` and uses this
module to convert one SysML part definition into the parser-free ``ModelSpec``
and ``Reduction`` and to emit the FMU through a SysML-agnostic backend. This
module owns no registry and registers no default builder; the concrete wrappers
in :mod:`pyfmi_sysml.builders` declare their own ``pyssp.builders`` entry
points.

The dialect imports are lazy, so importing this module (and therefore
``pyfmi_sysml``) does not import ``pycps_sysml`` and the reduction seam stays
intact.
"""

from __future__ import annotations

import os
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING

from pyfmi_sysml.parse import model_from_architecture
from pyfmi_sysml.reduction import to_reduction

if TYPE_CHECKING:
    from pycps_build.contract import ArtifactReceipt, BuildContext, BuildNode
    from pycps_sysml.model import Architecture, PartDefinition
    from pyfmi_interfaces.core import Reduction
    from pyfmi_interop.core import ModelSpec

__all__ = [
    "SysmlFmuBuilder",
    "reduction_for_part",
    "spec_for_part",
    "target_for_part",
]


def spec_for_part(
    architecture: Architecture,
    part: PartDefinition,
    *,
    name: str | None = None,
    step_size_s: float | None = None,
    realtime: bool = True,
) -> ModelSpec:
    """Project one SysML part onto the parser-free model specification."""
    return model_from_architecture(
        architecture,
        composition=architecture.stored_key(part),
        name=name or part.name,
        step_size_s=step_size_s,
        realtime=realtime,
    )


def reduction_for_part(
    architecture: Architecture,
    part: PartDefinition,
    *,
    base_index: int = 0,
) -> Reduction:
    """Reduce one SysML part onto the parser-free ``Reduction``."""
    return to_reduction(
        architecture,
        composition=architecture.stored_key(part),
        base_index=base_index,
    )


def target_for_part(
    architecture: Architecture,
    part: PartDefinition,
    context: BuildContext,
) -> Path:
    """Return the confined output path at which ``part`` is produced.

    An authored relative ``fmu_meta.source`` is normalized beneath
    ``context.output_dir`` at that same relative path. Absolute sources and
    relative sources whose normalization escapes through ``..`` are rejected.
    ``context.fmu_root`` and the current working directory are never production
    target roots. Without a source the target falls back to
    ``context.output_dir / "<part>.fmu"``.
    """
    from pycps_sysml.metadata.fmu_metadata import fmu_metadata

    metadata = fmu_metadata(architecture, part)
    if metadata is not None and metadata.source:
        source = Path(metadata.source)
        if source.is_absolute():
            raise ValueError(
                f"{part.name}: absolute FMU production target is not allowed: "
                f"{source}; use a path relative to output_dir"
            )
        normalized = Path(os.path.normpath(source))
        if normalized.parts[:1] == ("..",):
            raise ValueError(
                f"{part.name}: relative FMU production target {source} escapes "
                f"output_dir {context.output_dir}"
            )
        return context.output_dir / normalized
    return context.output_dir / f"{part.name}.fmu"


class SysmlFmuBuilder:
    """Reusable ``pycps_build.Builder`` for one producer's SysML parts.

    ``handles_part`` has the ``Builder.handles`` order: ``(part, architecture)``.
    ``emit`` receives the parser-free :class:`~pyfmi_interop.core.ModelSpec` and
    the target :class:`~pathlib.Path`, and must return the path of the written
    FMU (a ``Path`` or ``str``); returning ``None`` is an error.
    """

    def __init__(
        self,
        builder_id: str,
        handles_part: Callable[[PartDefinition, Architecture], bool],
        emit: Callable[[ModelSpec, Path], Path],
    ) -> None:
        self.id = builder_id
        self._handles_part = handles_part
        self._emit = emit

    def rank(
        self, part: PartDefinition, architecture: Architecture
    ) -> tuple[int, ...] | None:
        """Return ``(0,)`` when the predicate claims ``part``.

        Predicate builders are more specific than inheritance-based generic
        builders; use an explicit predicate when order among matches matters.
        """
        return (0,) if self._handles_part(part, architecture) else None

    def handles(self, part: PartDefinition, architecture: Architecture) -> bool:
        return self.rank(part, architecture) is not None

    def build(self, node: BuildNode, context: BuildContext) -> ArtifactReceipt:
        from pycps_build.contract import ArtifactReceipt

        target = target_for_part(context.architecture, node.part_def, context)
        target.parent.mkdir(parents=True, exist_ok=True)
        spec = spec_for_part(context.architecture, node.part_def)
        produced = self._emit(spec, target)
        if produced is None:
            raise TypeError(
                f"emit callback for {node.part_def.name!r} returned None; "
                "it must return the written FMU path"
            )
        return ArtifactReceipt(
            kind="fmu",
            path=Path(produced),
            identity=node.part_def.name,
        )
