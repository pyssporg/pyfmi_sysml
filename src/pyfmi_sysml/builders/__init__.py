"""Concrete ``pycps_build.Builder`` wrappers for the producer packages.

Each builder lives in its own module and declares a ``pyssp.builders`` entry
point. Producer packages and ``pycps_sysml`` dialect helpers are imported
lazily inside predicates or build methods, so importing ``pyfmi_sysml`` never
imports a producer or the dialect beyond the existing reduction bridge.

``pyfmi_sysml`` owns no registry and registers no default builder. The default
``ssp`` builder stays in ``pyssp_sysml`` and applies to composite nodes only.
Per-part settings come from ``BuildContext.builder_options`` keyed by part name.
"""

from __future__ import annotations

from pyfmi_sysml.builders.csv import CSV_BUILDER_ID, CsvBuilder
from pyfmi_sysml.builders.fmu import FMU_BUILDER_ID, FmuBuilder
from pyfmi_sysml.builders.interop import INTEROP_BUILDER_ID, InteropBuilder
from pyfmi_sysml.builders.me_to_cs import ME_TO_CS_BUILDER_ID, MeToCsBuilder
from pyfmi_sysml.builders.rpr import RPR_BUILDER_ID, RprBuilder
from pyfmi_sysml.builders.scenario import (
    SCENARIO_BUILDER_ID,
    ScenarioBuilder,
)

__all__ = [
    "CSV_BUILDER_ID",
    "FMU_BUILDER_ID",
    "INTEROP_BUILDER_ID",
    "ME_TO_CS_BUILDER_ID",
    "RPR_BUILDER_ID",
    "SCENARIO_BUILDER_ID",
    "CsvBuilder",
    "FmuBuilder",
    "InteropBuilder",
    "MeToCsBuilder",
    "RprBuilder",
    "ScenarioBuilder",
]
