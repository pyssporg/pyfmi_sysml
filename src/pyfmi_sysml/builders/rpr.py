"""RPR entity FMU builder: wraps ``pyfmi_rpr.build_entity_fmu``."""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path
from typing import TYPE_CHECKING

from pyfmi_sysml.builder import target_for_part
from pyfmi_sysml.builders._common import (
    MarkerBuilder,
    optional,
    options_for,
    validate_fmu_source,
)

if TYPE_CHECKING:
    from pycps_build.contract import ArtifactReceipt, BuildContext, BuildNode
    from pycps_sysml.model import Architecture, PartDefinition

RPR_BUILDER_ID = "rpr"


class RprBuilder(MarkerBuilder):
    """Build the RPR entity communication FMU for an RPR-marked part."""

    id = RPR_BUILDER_ID
    marker = "RprEntity"
    contract_attribute = "rpr_contract"

    def rank(
        self, part: PartDefinition, architecture: Architecture
    ) -> tuple[int, ...] | None:
        from pycps_build import inheritance_rank
        from pycps_sysml.model import effective_members

        marker_rank = inheritance_rank(architecture, part, self.marker)
        if self.contract_attribute in effective_members(
            architecture, part
        ).attributes:
            marker_rank = min(
                (candidate for candidate in (marker_rank, (0,)) if candidate),
                default=None,
            )
        return marker_rank

    def handles(self, part: PartDefinition, architecture: Architecture) -> bool:
        return self.rank(part, architecture) is not None

    def build(self, node: BuildNode, context: BuildContext) -> ArtifactReceipt:
        from pycps_build.contract import ArtifactReceipt
        from pyfmi_rpr import build_entity_fmu

        part = node.part_def
        options = options_for(context, part.name)
        target = target_for_part(context.architecture, part, context)
        target.parent.mkdir(parents=True, exist_ok=True)

        name = optional(options, "name", part.name)
        kwargs: dict[str, object] = {"name": name, "package": True}
        if options.get("step_size_s") is not None:
            kwargs["step_size_s"] = options["step_size_s"]
        if options.get("frame_mode") is not None:
            kwargs["frame_mode"] = options["frame_mode"]

        with tempfile.TemporaryDirectory(
            prefix=f".{part.name}_rpr_", dir=target.parent
        ) as temporary:
            produced = Path(build_entity_fmu(temporary, **kwargs))
            if not produced.is_file():
                raise FileNotFoundError(
                    f"pyfmi_rpr did not produce an FMU for part "
                    f"{part.name!r}: {produced}"
                )
            if produced.resolve() != target.resolve():
                if target.exists():
                    target.unlink()
                shutil.move(str(produced), str(target))
        path = validate_fmu_source(target, part.name)
        return ArtifactReceipt(kind="fmu", path=path, identity=part.name)
