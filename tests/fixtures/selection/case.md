# Case: selection

An explicit variant choice determines the sole FMU leaf beneath an SSP root.
An included package declares a prebuilt FMU that the root does not reference.

## Artifacts

- `selection.sysml` — the primary root, package `Selection`
- `support/support.sysml` — the included root, package `SelectionSupport`

**Conversion**: SysML v2 architecture loaded from two roots -> selected
architecture -> `pycps_build.BuildGraph` and metadata-relative FMU target
**Requirement / fault**: graph planning over the unselected architecture can
leave the variation unresolved or choose a different leaf; treating every
included FMU definition as reachable would add an include-only graph node
**Level**: component; real parsing, variation resolution, and graph planning
**Input**: authored here, no external source
**Expected**: selecting `leaf=alternativeLeaf` produces graph definitions `Root`
and `AlternativeLeaf` only, and the leaf target is
`output_dir/alternatives/Alternative.fmu`; `SelectionSupport::IncludedLeaf` is
loaded but has no graph node
**Independent oracle**: `build_graph` plans the selected architecture and
`target_for_part` computes the path from the selected leaf's metadata
**Comparison**: `tests/test_builder.py` asserts loaded definitions, exact graph
membership, and the exact output path; there is no golden because the contract
is graph membership and a path, not serialized bytes
**Normalization**: paths are compared as `pathlib.Path` values
**Volatile fields**: the test's temporary output root only
**Update policy**: change the fixture and `tests/test_builder.py` together;
there is no golden to regenerate
**Notes**: the include root follows the same directory/file naming rule as the
primary fixture
**Provenance**: synthetic, authored for this repository; no external source and
no licence obligation

## What this case proves

Explicit selections, not configuration provenance or unselected metadata, drive
graph membership and producer targets. Including an FMU definition does not by
itself make that definition part of the selected build.

## Update history

- 2026-12-22 — Fixture and record created for selected builder-led planning.
