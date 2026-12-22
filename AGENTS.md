# AGENTS

## Rules

1. **Don't assume. Surface tradeoffs.** If a contract is ambiguous, stop and say
   so rather than picking a behaviour silently.
2. **Minimum code that solves the problem.** Nothing speculative.
3. **Touch only what you must.** Clean up only your own mess.
4. **Define success criteria and verify.**

## Repository Focus

`pyfmi_sysml` is the SysML composition layer for the pyfmi artifact family. It
loads a SysML v2 architecture through `pycps_sysml`, reduces once to the
parser-free `Reduction`, and calls the emitters in `pyfmi_interfaces`; it also
owns the interop adapter flow — `parse`, `ModelSpec`, and `generate_adapter`
over `pyfmi_interop`'s core.

- Modules: `parse`/reduction (the one parser entry), `load_*` and
  `model_from_*` (architecture and `ModelSpec` hand-offs), `builder` (the
  `pycps_build.Builder` bridge), `builders` (package with one module per
  concrete producer wrapper, `_common.py` shared helpers, `pyssp.builders`
  entry points), `generate_adapter`, and `cli`
  (`pyfmi-sysml`).
- Concrete builders: `FmuBuilder` (`fmu`, validates any authored
  `FmuModel` source), `InteropBuilder` (`interop`, `FmuInterop`,
  `serialization`), `RprBuilder` (`rpr`, `RprEntity`/`rpr_contract`, `name`,
  `step_size_s`, `frame_mode`), `CsvBuilder` (`csv`, `CsvComponent`, required
  `csv_path`, `model_name`, `csv_path_parameter`, `runtime_library`,
  `copy_source_csv`), `ScenarioBuilder` (`scenario`, `ScenarioComponent`,
  required `scenario_path`, `guid`, `keep_build_dir`, `cmake_extra`), and
  `MeToCsBuilder` (`me_to_cs`, `MeToCsComponent`, required `ssp_path`, CLI
  flags as options; runs `python -m cs_fmu_packager` as a subprocess).
  Options live in `BuildContext.builder_options` keyed by part name; producer
  packages are imported lazily. Producer builders validate the produced FMU
  with the shared FMU-shape helper.
- Runtime dependencies: `pycps-build`, `pycps-sysml`, `pyfmi-interfaces`,
  `pyfmi-interop`, and `pycps-sysml-definitions`.
- FMI XML, the wire plane, and the runtime belong to the two lower packages;
  packaging (`pyfmi package`) stays in `pyfmi_interfaces`.
- `README.md` and `CHANGELOG.md` are the public record; current contracts live in
  `docs/breakdown/` where a tree exists.

## Hard constraints

- **One parse.** A source is loaded once; `generate_adapter` consumes the
  resulting `ParsedModel` and never reloads the source or re-resolves the export
  unit.
- **One dialect owner.** SysML v2 is parsed by `pycps_sysml.load`; never fork a
  parser, copy grammar, or import `sysmlpy` directly.
- **No wire plane, no runtime.** Emit the adapter tree through the public
  `pyfmi_interop.core` writer; do not add framing, transports, or scheduling
  here.
- **No hand-rolled FMI XML.** FMI documents come from
  `pyfmi_interfaces`/`pyssp_standard`, never from a private writer.
- **No model equations.** `user_step` and the model hooks are the implementer's
  place; this layer moves interfaces, not behaviour.
- **Source-taking commands live here.** `model-description`, `c-headers`,
  `c-runtime`, and `modelica` are `pyfmi-sysml`; `pyfmi package` stays in
  `pyfmi_interfaces`.
- **No registry and no default builder.** `pyfmi_sysml` declares entry points
  for the six concrete builders only; it never registers `ssp`. The default
  `ssp` builder remains in `pyssp_sysml` for composite nodes.

## Workspace rule

The workspace is this checkout. Sibling repositories — `pycps_sysml`,
`pyssp_sysml`, `pyfmi_interfaces`, `pyfmi_interop`,
`pycps_sysml_definitions`, `pysos_sysml`, and the `pyssp_workflow` consumer —
are read-only unless the task explicitly names one. Never scan outside this
checkout to infer a contract, and never treat an installed copy as more
authoritative than the workspace source.

## Environment

- Python >= 3.11.
- Install: `python3 -m venv venv && . venv/bin/activate && pip install -e ".[dev]"`.
- Tests: `python -m pytest`; the default subset is `python -m pytest -m "not slow"`.
- Lint: `ruff check src tests`.
