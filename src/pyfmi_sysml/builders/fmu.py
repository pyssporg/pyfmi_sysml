"""FmuModel validator: checks an already-built FMU and returns a receipt."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from pyfmi_sysml.builders._common import validate_fmu_source

if TYPE_CHECKING:
    from pycps_build.contract import ArtifactReceipt, BuildContext, BuildNode
    from pycps_sysml.model import Architecture, PartDefinition

FMU_BUILDER_ID = "fmu"


class FmuBuilder:
    """Validate the authored FMU source for an ``FmuModel`` part."""

    id = FMU_BUILDER_ID

    def rank(
        self, part: PartDefinition, architecture: Architecture
    ) -> tuple[int, ...] | None:
        from pycps_build import inheritance_rank
        from pycps_sysml.metadata.roles import FMU_MODEL_MARKER

        if part.name.rsplit("::", 1)[-1] == FMU_MODEL_MARKER:
            return None
        return inheritance_rank(architecture, part, FMU_MODEL_MARKER)

    def handles(self, part: PartDefinition, architecture: Architecture) -> bool:
        return self.rank(part, architecture) is not None

    def build(self, node: BuildNode, context: BuildContext) -> ArtifactReceipt:
        from pycps_build.contract import ArtifactReceipt
        from pycps_sysml.metadata.fmu_metadata import fmu_metadata

        part = node.part_def
        metadata = fmu_metadata(context.architecture, part)
        if metadata is None or not metadata.source:
            raise ValueError(
                f"{part.name}: FmuModel part must declare fmu_meta.source "
                "for graph execution; the FMU is not built by this step"
            )
        path = Path(metadata.source)
        if not path.is_absolute():
            if context.fmu_root is None:
                raise ValueError(
                    f"{part.name}: relative FMU source {path} requires an "
                    "explicit BuildContext.fmu_root; the current working "
                    "directory is not a source root"
                )
            path = context.fmu_root / path
        source = validate_fmu_source(path, part.name)
        return ArtifactReceipt(kind="fmu", path=source, identity=part.name)
