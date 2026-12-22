"""Shared helpers for the concrete producer builders."""

from __future__ import annotations

import zipfile
from collections.abc import Mapping
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pycps_build.contract import BuildContext
    from pycps_sysml.model import Architecture, PartDefinition


def options_for(context: BuildContext, part_name: str) -> Mapping[str, object]:
    options = context.builder_options or {}
    return options.get(part_name, {})


def required_option(
    options: Mapping[str, object], name: str, part_name: str
) -> object:
    if name not in options or options[name] is None or options[name] == "":
        raise ValueError(
            f"builder option {name!r} is required for part {part_name!r}"
        )
    return options[name]


def resolve_path(raw: str | Path, context: BuildContext) -> Path:
    path = Path(raw)
    if path.is_absolute():
        return path
    base = (
        context.architecture_path.parent
        if context.architecture_path is not None
        else Path.cwd()
    )
    return base / path


def path_value(
    raw: object, name: str, part_name: str, context: BuildContext
) -> Path:
    if not isinstance(raw, (str, Path)):
        raise ValueError(
            f"builder option {name!r} for part {part_name!r} must be a str or "
            f"Path, got {type(raw).__name__}"
        )
    return resolve_path(raw, context)


def required_path(
    options: Mapping[str, object], name: str, part_name: str, context: BuildContext
) -> Path:
    return path_value(
        required_option(options, name, part_name), name, part_name, context
    )


def optional_path(
    options: Mapping[str, object], name: str, part_name: str, context: BuildContext
) -> Path | None:
    raw = options.get(name)
    if raw is None:
        return None
    return path_value(raw, name, part_name, context)


def optional(
    options: Mapping[str, object], name: str, default: object
) -> object:
    value = options.get(name, default)
    return default if value is None else value


def validate_fmu_source(path: Path, part_name: str) -> Path:
    """Check ``path`` is an extracted FMU directory or FMU zip archive."""

    if path.is_dir():
        if not (path / "modelDescription.xml").is_file():
            raise ValueError(
                f"{part_name}: extracted FMU source {path} has no "
                "modelDescription.xml"
            )
        return path
    if not path.is_file():
        raise FileNotFoundError(
            f"{part_name}: FMU source does not exist: {path}"
        )
    try:
        with zipfile.ZipFile(path) as archive:
            names = set(archive.namelist())
    except zipfile.BadZipFile as error:
        raise ValueError(
            f"{part_name}: FMU source {path} is not a ZIP archive"
        ) from error
    if "modelDescription.xml" not in names:
        raise ValueError(
            f"{part_name}: FMU source {path} has no modelDescription.xml"
        )
    return path


class MarkerBuilder:
    """Base for builders that claim one part-type marker."""

    id = ""
    marker = ""

    def rank(
        self, part: PartDefinition, architecture: Architecture
    ) -> tuple[int, ...] | None:
        from pycps_build import inheritance_rank

        if not self.marker:
            return None
        return inheritance_rank(architecture, part, self.marker)

    def handles(self, part: PartDefinition, architecture: Architecture) -> bool:
        return self.rank(part, architecture) is not None
