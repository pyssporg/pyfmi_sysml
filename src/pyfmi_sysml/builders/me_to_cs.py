"""ME-to-CS FMU builder: invokes the ``cs-fmu-packager`` CLI."""

from __future__ import annotations

import subprocess
import sys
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

ME_TO_CS_BUILDER_ID = "me_to_cs"

_OPTION_FLAGS = (
    ("vcpkg_root", "--vcpkg-root"),
    ("c_headers", "--c-headers"),
    ("step_size", "--step-size"),
    ("communication_step", "--communication-step"),
    ("report", "--report"),
)


class MeToCsBuilder(MarkerBuilder):
    """Package one Model Exchange SSP into a CS FMU for a ``MeToCsComponent``."""

    id = ME_TO_CS_BUILDER_ID
    marker = "MeToCsComponent"

    def build(self, node: BuildNode, context: BuildContext) -> ArtifactReceipt:
        from pycps_build.contract import ArtifactReceipt

        part = node.part_def
        options = options_for(context, part.name)
        ssp_path = required_path(options, "ssp_path", part.name, context)
        target = target_for_part(context.architecture, part, context)
        target.parent.mkdir(parents=True, exist_ok=True)

        command = [
            sys.executable,
            "-m",
            "cs_fmu_packager",
            str(ssp_path),
            "-o",
            str(target),
        ]
        for option, flag in _OPTION_FLAGS:
            value = options.get(option)
            if value is not None:
                command.extend([flag, str(value)])
        if options.get("verbose"):
            command.append("--verbose")

        completed = subprocess.run(
            command, capture_output=True, text=True, check=False
        )
        if completed.returncode != 0:
            detail = (completed.stderr or completed.stdout or "").strip()
            raise RuntimeError(
                f"cs_fmu_packager failed for part {part.name!r} "
                f"with exit code {completed.returncode}: {detail}"
            )
        if not target.is_file():
            raise FileNotFoundError(
                f"cs_fmu_packager did not produce an FMU for part "
                f"{part.name!r}: {target}"
            )
        path = validate_fmu_source(target, part.name)
        return ArtifactReceipt(kind="fmu", path=path, identity=part.name)
