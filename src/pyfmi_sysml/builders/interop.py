"""Interop FMU builder: wraps ``pyfmi_interop.compile_model``."""

from __future__ import annotations

import zipfile
from pathlib import Path
from typing import TYPE_CHECKING

from pyfmi_sysml.builder import spec_for_part, target_for_part
from pyfmi_sysml.builders._common import MarkerBuilder, options_for

if TYPE_CHECKING:
    from pycps_build.contract import ArtifactReceipt, BuildContext, BuildNode

INTEROP_BUILDER_ID = "interop"


class InteropBuilder(MarkerBuilder):
    """Build one interop FMU from an ``FmuInterop`` part."""

    id = INTEROP_BUILDER_ID
    marker = "FmuInterop"

    def build(self, node: BuildNode, context: BuildContext) -> ArtifactReceipt:
        from pycps_build.contract import ArtifactReceipt
        from pyfmi_interop import BuildConfig, compile_model

        part = node.part_def
        options = options_for(context, part.name)
        spec = spec_for_part(context.architecture, part)
        target = target_for_part(context.architecture, part, context)
        target.parent.mkdir(parents=True, exist_ok=True)
        out_dir = target.parent / f"{target.stem}_model"
        out_dir.mkdir(parents=True, exist_ok=True)

        kwargs: dict[str, object] = {"out_dir": out_dir, "out_fmu": target}
        serialization = options.get("serialization")
        if serialization is not None:
            kwargs["config"] = BuildConfig(serialization=str(serialization))

        compilation = compile_model(spec, **kwargs)
        produced = Path(compilation.fmu)
        if not produced.is_file():
            raise FileNotFoundError(
                f"interop compile_model did not produce an FMU for part "
                f"{part.name!r}: {produced}"
            )
        try:
            with zipfile.ZipFile(produced) as archive:
                names = set(archive.namelist())
        except zipfile.BadZipFile as error:
            raise ValueError(
                f"interop FMU {produced} for part {part.name!r} is not a ZIP "
                "archive"
            ) from error
        if "modelDescription.xml" not in names:
            raise ValueError(
                f"interop FMU {produced} for part {part.name!r} has no "
                "modelDescription.xml"
            )
        return ArtifactReceipt(kind="fmu", path=produced, identity=part.name)
