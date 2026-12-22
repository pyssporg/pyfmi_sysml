# pyfmi_sysml

SysML ingestion for the FMI interface generators. Contributors read
[`AGENTS.md`](AGENTS.md).

`pyfmi_sysml` loads a SysML v2 architecture through
[`pycps_sysml`](https://github.com/pyssporg/pycps_sysml), reduces it once to
the parser-free `Reduction` defined by `pyfmi_interfaces`, and calls that
package's emitters. It also owns the interop adapter flow: `parse` extracts
attribute values from the reduction and maps them to a `ModelSpec`, and
`generate_adapter` emits the generated model tree through interop's public
`generate_model`.
`load_architecture(source, *, includes=(), core_definitions=True, composition=None,
selections=None)` makes one `pycps_sysml.load` call. With core definitions enabled,
caller include roots come first and the bundled `PysspCore`, `PyfmiInterop`, and
`PyfmiProducers` roots are appended, deduplicated by resolved path; with them
disabled, only caller roots are passed unchanged. When `composition` is supplied,
non-empty `selections` resolve its variation points with `SSP_ROLES` and enforce
constraints, matching `pyssp_sysml.generate_ssp`; the returned selected
architecture is ready for `build_graph` and builders. Configuration names remain
provenance, never a substitute for explicit selections. The conditional
`load_with_definitions` and `load_with_interop` helpers retain their import-driven
policy. Export selection ignores the bundled `FmuInterop` role unless the authored
architecture imports `PyfmiInterop`; direct import and explicit composition still
select it.
The FMI interface model, its emitters, and `pyfmi package` live in
`pyfmi_interfaces`; `pyfmi_interop` owns the protobuf `ModelSpec` and the adapter
model on one versioned wire, and takes only its FMI facade from
`pyfmi_interfaces`. This package is the composition layer that owns the SysML
reader and the source-taking command line.

## Install

`pyfmi_sysml` requires Python 3.11 or newer and depends on `pycps-build`,
`pycps-sysml`, `pyfmi-interfaces`, `pyfmi-interop`, and
`pycps-sysml-definitions`.

```bash
python3 -m venv venv
./venv/bin/pip install -e ".[dev]"
```

## CLI

`pyfmi-sysml` has four source-taking commands:

- `model-description` — write `<out>/modelDescription.xml` for the selected component
- `c-headers` — write the C interface headers
- `c-runtime` — write the C headers and the C++17 FMI runtime
- `modelica` — write the Modelica interface package

Each accepts a `.sysml` file or a directory of them, `--composition`,
`--include PATH` (repeatable package root, appended in flag order), and
`-o/--output` (default `build/`). `--core-definitions` is sugar for one root:
it appends `pycps_sysml_definitions.core_definitions()` after every `--include`.
Per command: `model-description` adds
`--component`, `--generation-time`, and `--base-index`; `c-headers` adds
`--component`, `--prefix`, and `--base-index`; `c-runtime` adds those plus
`--omit`; `modelica` adds `--package` and `--within`.

```text
usage: pyfmi-sysml [-h] COMMAND ...
```

## Library

```python
from pyfmi_sysml import to_reduction

reduction = to_reduction("model.sysml")
```

The same public reduction names are available: `to_reduction`, `components`,
`component`, `component_interface`, `fmu_units`, `resolve_system`,
`export_identity`, `direction_causality`, and `architecture`. The four
source-taking wrappers mirror the emitter names and accept a source, an
architecture, or an existing `Reduction`; a path source also accepts
`includes=[...]` package roots, which `architecture` and `to_reduction` take
too.

The interop adapter path parses once and never reloads the source:

```python
from pyfmi_sysml import generate_adapter, parse

parsed = parse("model.sysml")
target = generate_adapter(parsed, "build/adapter")
```

Also exported: `load_model`, `load_architecture`, `model_from_architecture`,
`model_from_sysml`, `ParsedModel`,
`interop_definitions`, `producers_definitions`, `load_with_interop`, `DEFAULT_STEP_SIZE_S`, and
`DEFAULT_STRING_CAPACITY`.

## Builder bridge

`pyfmi_sysml.builder` is the bridge for a producer builder implementing
`pycps_build.Builder`: `spec_for_part` and `reduction_for_part` convert one
SysML part to the parser-free `ModelSpec` and `Reduction`, `target_for_part`
resolves a relative authored `fmu_meta.source` beneath `BuildContext.output_dir`
at that same normalized relative path (falling back to `output_dir/<part>.fmu`),
and `SysmlFmuBuilder` wraps a `handles` predicate and an `emit(ModelSpec, Path)`
callback into a reusable builder that returns an `ArtifactReceipt`. Absolute
production targets and relative targets whose normalization escapes through
`..` are rejected before output directories are created. Neither `fmu_root` nor
the cwd is a production target root.

`pyfmi_sysml.builders` provides six concrete wrappers, one module
each (`fmu.py`, `interop.py`, `rpr.py`, `csv.py`, `scenario.py`,
`me_to_cs.py`) sharing common helpers in `_common.py`. The `CsvComponent` and
`ScenarioComponent` FMU bases and their default parameter ports ship in the
shared `producers.sysml` vocabulary (`package PyfmiProducers`). Each wrapper
declares a `pyssp.builders` entry point, imports its producer package and the
`pycps_sysml` dialect helpers lazily, and reads per-part settings from
`BuildContext.builder_options` keyed by `node.part_def.name`:

| Builder | id | Claims parts by | Options |
| --- | --- | --- | --- |
| `FmuBuilder` | `fmu` | specializes `FmuModel`; lowest-precedence generic claim | validates the declared `fmu_meta.source`; accepts an FMU zip or extracted FMU directory |
| `InteropBuilder` | `interop` | specializes `FmuInterop` | optional `serialization` |
| `RprBuilder` | `rpr` | named `RprEntity`, specializes `RprEntity`, or exposes `rpr_contract` | optional `name` (default part name), `step_size_s`, `frame_mode` |
| `CsvBuilder` | `csv` | specializes `CsvComponent` | required `csv_path`; optional `model_name` (default part name), `csv_path_parameter` (default `csv_path`), `runtime_library`, `copy_source_csv` (default `true`) |
| `ScenarioBuilder` | `scenario` | specializes `ScenarioComponent` | required `scenario_path`; optional `guid`, `keep_build_dir`, `cmake_extra` |
| `MeToCsBuilder` | `me_to_cs` | specializes `MeToCsComponent` | required `ssp_path`; optional `vcpkg_root`, `c_headers`, `step_size`, `communication_step`, `report`, `verbose` |

Relative path options resolve against `BuildContext.architecture_path.parent`
when set, otherwise the cwd. Missing required options raise a `ValueError`
naming the part and option. `MeToCsBuilder` runs the `cs-fmu-packager` CLI
(`python -m cs_fmu_packager ... -o <target>`) as a subprocess, matching its
standalone-CLI role; its real build requires `cs-fmu-packager` with
CMake/vcpkg/SUNDIALS and is not verified end to end in this workspace.

Every producer builder validates its written FMU through the shared FMU-shape
check before returning a receipt. `FmuBuilder` applies the same check to an
already-authored absolute source, or to a relative source beneath an explicit
`BuildContext.fmu_root`; a relative source without that root is rejected rather
than resolved through the cwd. It never writes, stages, or copies the artifact.
`pyfmi_sysml` owns no
registry and registers no `ssp` entry point. The builders above are concrete
wrappers resolved by `pycps_build.BuilderRegistry`; lower inheritance rank wins,
with marker producers ranked ahead of the generic `FmuModel` claim. The default
`ssp` builder stays in `pyssp_sysml` and applies to composite nodes only.

## Examples

Runnable walkthroughs live in [`examples/`](examples/README.md): one FMI XML
document per leaf, the Modelica package, a C++17 runtime compiled to a loadable
FMU, and the interop adapter. Each directory has its own README and writes only
under `build/`. Start with:

```bash
python examples/model-description/build.py
```

## Development

Install the dev extra as above, then:

```bash
./venv/bin/python -m pytest                    # everything
./venv/bin/python -m pytest -m "not slow"      # the default subset
./venv/bin/ruff check src tests
```

`pyproject.toml` carries the explicit ruff selection. Contributor rules, cross-
repository boundaries, and the one-parse contract are in
[`AGENTS.md`](AGENTS.md).
