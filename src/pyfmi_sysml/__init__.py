"""SysML ingestion and interop composition for the FMI interface generators.

This composition package owns the only SysML reader: :func:`to_reduction`
loads through ``pycps_sysml`` once and produces the parser-free ``Reduction``
that every ``pyfmi_interfaces`` emitter consumes. The source-taking generator
wrappers, the interop adapter flow (``parse`` once, then ``generate_adapter``),
and the ``pyfmi-sysml`` command line live here; FMI packaging stays in
``pyfmi_interfaces``, and the SysML-free generator, runtime, and packager stay
in ``pyfmi_interop``.
"""

from pyfmi_sysml.builder import (
    SysmlFmuBuilder,
    reduction_for_part,
    spec_for_part,
    target_for_part,
)
from pyfmi_sysml.builders import (
    CSV_BUILDER_ID,
    FMU_BUILDER_ID,
    INTEROP_BUILDER_ID,
    ME_TO_CS_BUILDER_ID,
    RPR_BUILDER_ID,
    SCENARIO_BUILDER_ID,
    CsvBuilder,
    FmuBuilder,
    InteropBuilder,
    MeToCsBuilder,
    RprBuilder,
    ScenarioBuilder,
)
from pyfmi_sysml.definitions import (
    interop_definitions,
    load_with_definitions,
    load_with_interop,
    producers_definitions,
)
from pyfmi_sysml.generate import (
    generate_c_headers,
    generate_c_runtime,
    generate_model_description,
    generate_modelica,
)
from pyfmi_sysml.generate_adapter import generate_adapter
from pyfmi_sysml.parse import (
    DEFAULT_STEP_SIZE_S,
    DEFAULT_STRING_CAPACITY,
    ParsedModel,
    load_architecture,
    load_model,
    model_from_architecture,
    model_from_sysml,
    parse,
)
from pyfmi_sysml.reduction import (
    architecture,
    component,
    component_interface,
    components,
    direction_causality,
    export_identity,
    fmu_units,
    resolve_system,
    to_reduction,
)

__version__ = "0.3.0"

__all__ = [
    "__version__",
    "CSV_BUILDER_ID",
    "CsvBuilder",
    "FMU_BUILDER_ID",
    "FmuBuilder",
    "DEFAULT_STEP_SIZE_S",
    "DEFAULT_STRING_CAPACITY",
    "INTEROP_BUILDER_ID",
    "InteropBuilder",
    "ME_TO_CS_BUILDER_ID",
    "MeToCsBuilder",
    "ParsedModel",
    "RPR_BUILDER_ID",
    "RprBuilder",
    "SCENARIO_BUILDER_ID",
    "ScenarioBuilder",
    "SysmlFmuBuilder",
    "architecture",
    "component",
    "component_interface",
    "components",
    "direction_causality",
    "export_identity",
    "fmu_units",
    "generate_adapter",
    "generate_c_headers",
    "generate_c_runtime",
    "generate_model_description",
    "generate_modelica",
    "interop_definitions",
    "load_architecture",
    "load_model",
    "load_with_definitions",
    "load_with_interop",
    "producers_definitions",
    "model_from_architecture",
    "model_from_sysml",
    "parse",
    "reduction_for_part",
    "resolve_system",
    "spec_for_part",
    "target_for_part",
    "to_reduction",
]
