"""Scenario FMU builder: wraps ``pyfmi_scenario.package_scenario``."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from pyfmi_sysml.builder import target_for_part
from pyfmi_sysml.builders._common import (
    MarkerBuilder,
    options_for,
    required_path,
    validate_fmu_source,
)

if TYPE_CHECKING:
    from pycps_build.contract import ArtifactReceipt, BuildContext, BuildNode

SCENARIO_BUILDER_ID = "scenario"


class ScenarioBuilder(MarkerBuilder):
    """Package one scenario FMU from a ``ScenarioComponent`` part."""

    id = SCENARIO_BUILDER_ID
    marker = "ScenarioComponent"

    def build(self, node: BuildNode, context: BuildContext) -> ArtifactReceipt:
        from pycps_build.contract import ArtifactReceipt
        from pyfmi_scenario.packaging import package_scenario

        part = node.part_def
        options = options_for(context, part.name)
        scenario_path = required_path(
            options, "scenario_path", part.name, context
        )
        target = target_for_part(context.architecture, part, context)
        target.parent.mkdir(parents=True, exist_ok=True)

        kwargs: dict[str, object] = {}
        for key in ("guid", "keep_build_dir", "cmake_extra"):
            value = options.get(key)
            if value is not None:
                kwargs[key] = value

        produced = package_scenario(scenario_path, target, **kwargs)
        path = validate_fmu_source(Path(produced), part.name)
        return ArtifactReceipt(kind="fmu", path=path, identity=part.name)
