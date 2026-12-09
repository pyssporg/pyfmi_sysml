"""Shared generate/build/package step for the multi-unit system example.

Both scripts export one FMU per ``:> FmuInterop`` unit and never merge several
units into one IR.  Keeping the packaging block here means ``build_one.py`` and
``build_all.py`` cannot drift in how they call ``package_fmu`` on the
``psysml2`` FMI layer.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from pyfmi_interop import build_model, model_from_dict, package_fmu
from pyfmi_interop.core import BuildConfig
from pyfmi_sysml import (
    ParsedModel,
    fmu_units,
    generate_adapter,
    model_from_architecture,
    to_reduction,
)


def fmu_unit_names(architecture: Any) -> list[str]:
    """Every exportable ``:> FmuModel`` leaf, sorted by name."""

    return [definition.name for definition in fmu_units(architecture)]


def build_unit(
    architecture: Any,
    unit: str,
    out_dir: str | Path,
    *,
    serialization: str = "protobuf",
) -> tuple[Any, Path, Path]:
    """Generate, build and package one unit under ``out_dir``.

    The model is the unit's own interface (``composition=unit``), never the
    container that composes it.  Returns ``(model, model_dir, fmu_path)``.
    """

    root = Path(out_dir)
    model_dir = root / "model"
    build_dir = root / "build"

    model = model_from_architecture(
        architecture,
        composition=unit,
        name=unit,
        realtime=False,
    )
    parsed = ParsedModel(
        spec=model,
        reduction=to_reduction(architecture, composition=unit),
        unit=unit,
    )
    generate_adapter(
        parsed,
        model_dir,
        BuildConfig(serialization=serialization),
    )
    library = build_model(model_dir, build_dir=build_dir)
    fmu_path = package_psysml2(model_dir, library, root / f"{unit}.fmu")
    return model, model_dir, fmu_path


def package_psysml2(model_dir: str | Path, library: str | Path, fmu_path: str | Path) -> Path:
    """Package a ``psysml2`` adapter tree exactly as the adapter example does."""

    directory = Path(model_dir)
    payload = json.loads((directory / "model.json").read_text(encoding="utf-8"))
    effective = model_from_dict(payload)
    return package_fmu(directory, library, fmu_path, model=effective)
