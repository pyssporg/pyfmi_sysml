# Changelog

All notable changes to this project will be documented in this file.

## [Unreleased]

### Added

- Add `FmuBuilder` (`fmu`), a generic `FmuModel` validator selected by the
  inheritance rank. It checks the declared source is an extracted FMU directory
  or a ZIP with `modelDescription.xml` and returns an `fmu` receipt without
  writing or copying the artifact. Relative sources require an explicit
  `BuildContext.fmu_root`; the cwd is never a fallback. Producer builders run
  the same validation on their outputs.
- Re-export `producers_definitions()` and add `PyfmiProducers` to the
  conditional include roots, so the shared CSV and scenario FMU bases and their
  default parameter ports load only when a model imports them.

### Changed

- `load_architecture` calls `pycps_sysml.load` once with ordered,
  resolved-path-deduplicated caller and bundled definition roots by default;
  `core_definitions=False` passes only caller roots unchanged. Optional
  `composition` and `selections` apply `pyssp_sysml`-compatible variation
  resolution and constraint enforcement before graph planning. The conditional
  `load_with_definitions`/`load_with_interop` helpers are unchanged; implicit
  export selection ignores an unused bundled `FmuInterop` role.
- Producer targets from relative `fmu_meta.source` now stay beneath
  `BuildContext.output_dir`; absolute targets and normalized `..` escapes are
  rejected instead of writing to `fmu_root`, the cwd, or an external path.
- Builders now implement `rank(part, architecture)` for inheritance-based
  selection; marker producers rank ahead of the generic `FmuModel` validator.
- Pin `pycps-sysml-definitions` to its v0.3.0 release wheel.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.3.0] - 2026-12-10

### Changed

- Follow `pyfmi_interfaces` 0.7: a `Reduction` carries one component, and the
  component's own name is the model name and guid key. System qualification
  (`ExportIdentity.system`, `.direct`, `component_guid`) is gone.
- `to_reduction` returns one component; a unit that exports several requires
  `component=` (`generate_adapter` and the source-taking wrappers forward it).
- `generate_model_description` writes `<out>/modelDescription.xml`; the C header
  stem is always `<package>_<component>`, with no direct-name collapse.
- `generate_adapter` uses interop's `generate_model` and writes the FMI
  `modelDescription.xml` through interop's reduction bridge. `adapter_from_reduction`
  is no longer re-exported.
- Pinned `pyfmi-interfaces` to its v0.7.0 and `pyfmi-interop` to its v0.8.0
  release wheels.

### Tests and examples

- Follow interop's current `model.json` IR: read the effective model with
  `model_from_dict` and pass its `fmi_value_reference` values to the FMI
  runners. `load_adapter_model`/`wire_model_from_adapter_json` are gone.
- Set `transport`/`local_address`/`peer_address` through the FMI parameter
  interface, not the process environment, in the exchange tests.
- Package the adapter and system examples with `package_fmu(model_dir, library,
  out, model=model_from_dict(...))`; the XML is `<out>/modelDescription.xml`.

### Removed

- `adapter_from_reduction` from the public surface (the interop adapter facade
  was removed upstream).

## [0.2.0] - 2026-11-24

### Added

- Absorb the SysML ingestion and interop adapter flow from `pyfmi_interop`:
  `parse`, `load_model`, `load_architecture`, `model_from_architecture`,
  `model_from_sysml`, `ParsedModel`, `generate_adapter`,
  `adapter_from_reduction`, and the parser-free `Reduction` hand-off now live
  here.
- Re-export the `PyfmiInterop` vocabulary (`interop_definitions`,
  `load_with_interop`) from `pyssp_sysml_definitions`.
- Move the SysML examples and the interop sysml test suite into this package.

### Changed

- Generate the adapter from the interop core (`pyfmi_interop.core.adapter`);
  this package owns ingestion, not the wire plane.
- `generate_adapter` now uses interop's public `write_adapter_tree`; the private
  adapter imports (`_select_component`, `_require_fmi_layer`, `_write`,
  `_strip_default_experiment`) are gone.
- Attribute semantics moved to `pyfmi_interop.core.attributes`; `parse` only
  extracts plain values, and `DEFAULT_STEP_SIZE_S` / `DEFAULT_STRING_CAPACITY`
  are re-exported from interop.
- `load_with_interop` moved here from `pyssp_sysml_definitions`; the vocabulary
  package now ships paths only.
- Depend on `pyfmi-interop` at runtime; `pyfmi_interop` is now SysML-free.

## [0.1.0] - 2026-11-22

### Added

- Add `pyfmi_sysml`, the SysML composition layer: `to_reduction` loads through
  `pycps_sysml2` once and returns the parser-free `Reduction` that every
  `pyfmi_interfaces` emitter consumes.
- Move the reduction module wholesale from `pyfmi_interfaces`, keeping
  `to_reduction`, `components`, `component`, `component_interface`, `fmu_units`,
  `resolve_system`, `export_identity`, `direction_causality`, and
  `architecture`.
- Add the `pyfmi-sysml` console script with the four source-taking commands
  `model-description`, `c-headers`, `c-runtime`, and `modelica`, preserving
  their flags and output semantics.
- Add source-taking generator wrappers and the source-driven test suite,
  fixtures, goldens, Simulink prototype, iterative walkthrough, and examples.
