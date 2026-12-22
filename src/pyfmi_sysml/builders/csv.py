"""CSV FMU builder: wraps ``pyfmi_csv.package_fmu_from_csv``."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from pyfmi_sysml.builder import target_for_part
from pyfmi_sysml.builders._common import (
    MarkerBuilder,
    optional,
    options_for,
    required_path,
    validate_fmu_source,
)

if TYPE_CHECKING:
    from pycps_build.contract import ArtifactReceipt, BuildContext, BuildNode

CSV_BUILDER_ID = "csv"


class CsvBuilder(MarkerBuilder):
    """Package one CSV-backed FMU from a ``CsvComponent`` part."""

    id = CSV_BUILDER_ID
    marker = "CsvComponent"

    def build(self, node: BuildNode, context: BuildContext) -> ArtifactReceipt:
        from pycps_build.contract import ArtifactReceipt
        from pyfmi_csv.packaging import package_fmu_from_csv

        part = node.part_def
        options = options_for(context, part.name)
        csv_path = required_path(options, "csv_path", part.name, context)
        target = target_for_part(context.architecture, part, context)
        target.parent.mkdir(parents=True, exist_ok=True)

        produced = package_fmu_from_csv(
            csv_path,
            target,
            model_name=str(optional(options, "model_name", part.name)),
            csv_path_parameter=str(
                optional(options, "csv_path_parameter", "csv_path")
            ),
            runtime_library=options.get("runtime_library"),
            copy_source_csv=bool(optional(options, "copy_source_csv", True)),
        )
        path = validate_fmu_source(Path(produced), part.name)
        return ArtifactReceipt(kind="fmu", path=path, identity=part.name)
