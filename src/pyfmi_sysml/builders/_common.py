"""Shared helpers for the concrete producer builders."""

from __future__ import annotations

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


class MarkerBuilder:
    """Base for builders that claim one part-type marker."""

    id = ""
    marker = ""

    def handles(self, part: PartDefinition, architecture: Architecture) -> bool:
        from pycps_sysml.metadata.helpers import specializes_marker_deep

        return specializes_marker_deep(architecture, part, self.marker)
