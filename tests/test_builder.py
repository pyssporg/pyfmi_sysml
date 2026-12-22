"""Bridge: SysML parts become ``pycps_build`` builder inputs and receipts.

These tests pin the helper functions and the reusable ``SysmlFmuBuilder``
against the existing fixture architectures, and pin that selection works
through a real ``pycps_build.BuilderRegistry`` (by predicate and by override)
without pyfmi_sysml owning a registry.
"""

from __future__ import annotations

from pathlib import Path

from conftest import fixture_path
from pycps_build import (
    ArtifactReceipt,
    BuildContext,
    BuildNode,
    BuildScope,
    Builder,
    BuilderRegistry,
    build_graph,
)
from pyfmi_interfaces.core import Reduction
from pyfmi_interop.core import ModelSpec
import pytest

from pyfmi_sysml import (
    SysmlFmuBuilder,
    load_architecture,
    reduction_for_part,
    spec_for_part,
    target_for_part,
)

pytestmark = pytest.mark.unit


def _generator_architecture():
    architecture = load_architecture(
        fixture_path("generator", "generator.sysml")
    )
    return architecture, architecture.get_part_def("Generator")


def _context(
    architecture,
    *,
    output_dir: Path,
    fmu_root: Path | None = None,
    composition: str = "Generator",
) -> BuildContext:
    return BuildContext(
        architecture=architecture,
        composition=composition,
        output_dir=output_dir,
        fmu_root=fmu_root,
    )


def test_spec_for_part_returns_a_model_spec() -> None:
    architecture, part = _generator_architecture()

    spec = spec_for_part(architecture, part, step_size_s=0.05, realtime=False)

    assert isinstance(spec, ModelSpec)
    assert spec.name == "Generator"
    assert spec.step_size_s == 0.05
    assert not spec.realtime


def test_reduction_for_part_returns_a_reduction() -> None:
    architecture, part = _generator_architecture()

    reduction = reduction_for_part(architecture, part)

    assert isinstance(reduction, Reduction)
    assert reduction.component.name == "Generator"


def test_target_for_part_resolves_relative_source_against_output_dir(
    tmp_path: Path,
) -> None:
    architecture, part = _generator_architecture()
    output_dir = tmp_path / "out"
    context = _context(
        architecture,
        output_dir=output_dir,
        fmu_root=tmp_path / "read-only-fmus",
    )

    target = target_for_part(architecture, part, context)

    assert target == output_dir / "build" / "Generator.fmu"


def test_target_for_part_relative_source_does_not_use_cwd(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    architecture, part = _generator_architecture()
    monkeypatch.chdir(tmp_path)
    output_dir = tmp_path / "out"
    context = _context(architecture, output_dir=output_dir)

    target = target_for_part(architecture, part, context)

    assert target == output_dir / "build" / "Generator.fmu"


def _source_architecture(tmp_path: Path, source_path: str):
    model = f"""package ProducedTarget {{
  private import ScalarValues::*;
  private import PysspCore::*;

  port def Signal {{
    attribute value : Real;
  }}

  attribute def LeafFmu :> FmuMetadata {{
    attribute source = "{source_path}";
  }}

  part def Leaf :> FmuModel {{
    attribute fmu_meta : LeafFmu;
    out port y : Signal;
  }}
}}
"""
    source = tmp_path / "target.sysml"
    source.write_text(model, encoding="utf-8")
    architecture = load_architecture(source)
    return architecture, architecture.get_part_def("Leaf")


def test_target_for_part_rejects_an_absolute_source(tmp_path: Path) -> None:
    absolute = tmp_path / "external" / "Leaf.fmu"
    architecture, part = _source_architecture(tmp_path, absolute.as_posix())
    context = _context(
        architecture,
        composition="Leaf",
        output_dir=tmp_path / "out",
        fmu_root=tmp_path / "fmu_root",
    )

    with pytest.raises(ValueError, match="absolute"):
        target_for_part(architecture, part, context)


@pytest.mark.parametrize("source", ["../escape.fmu", "nested/../../escape.fmu"])
def test_target_for_part_rejects_relative_output_escapes(
    tmp_path: Path, source: str
) -> None:
    architecture, part = _source_architecture(tmp_path, source)
    context = _context(
        architecture,
        composition="Leaf",
        output_dir=tmp_path / "out",
    )

    with pytest.raises(ValueError, match="escapes"):
        target_for_part(architecture, part, context)


def test_selected_architecture_drives_graph_membership_and_targets(
    tmp_path: Path,
) -> None:
    architecture = load_architecture(
        fixture_path("selection", "selection.sysml"),
        includes=(fixture_path("selection", "support"),),
        composition="Root",
        selections={"leaf": "alternativeLeaf"},
    )
    graph = build_graph(architecture, "Root")
    output_dir = tmp_path / "out"
    context = _context(
        architecture,
        composition="Root",
        output_dir=output_dir,
        fmu_root=tmp_path / "read-only-fmus",
    )

    assert "SelectionSupport::IncludedLeaf" in architecture.part_definitions
    assert {node.part_def.name for node in graph.nodes} == {
        "Root",
        "AlternativeLeaf",
    }
    assert target_for_part(
        architecture, architecture.get_part_def("AlternativeLeaf"), context
    ) == output_dir / "alternatives" / "Alternative.fmu"


def test_target_for_part_falls_back_to_output_dir_without_source(
    tmp_path: Path,
) -> None:
    architecture = load_architecture(
        fixture_path("minimal", "minimal.sysml")
    )
    part = architecture.get_part_def("Scale")
    output_dir = tmp_path / "out"
    context = _context(
        architecture,
        composition="Root",
        output_dir=output_dir,
        fmu_root=tmp_path / "fmu_root",
    )

    target = target_for_part(architecture, part, context)

    assert target == output_dir / "Scale.fmu"


def test_sysml_fmu_builder_emits_and_returns_a_receipt(
    tmp_path: Path,
) -> None:
    architecture, part = _generator_architecture()
    fmu_root = tmp_path / "fmu_root"
    output_dir = tmp_path / "out"
    node = BuildNode(key="Generator", part_def=part, scope=BuildScope.LEAF)
    context = _context(
        architecture, output_dir=output_dir, fmu_root=fmu_root
    )
    calls: list[tuple[ModelSpec, Path]] = []

    def emit(spec: ModelSpec, target: Path) -> Path:
        calls.append((spec, target))
        target.write_text("fmu", encoding="utf-8")
        return target

    builder = SysmlFmuBuilder(
        "producer-x",
        lambda candidate, arch: candidate.name == "Generator",
        emit,
    )

    assert isinstance(builder, Builder)
    assert builder.id == "producer-x"
    assert builder.handles(part, architecture)
    minimal = load_architecture(fixture_path("minimal", "minimal.sysml"))
    assert not builder.handles(minimal.get_part_def("Scale"), minimal)

    receipt = builder.build(node, context)

    expected = output_dir / "build" / "Generator.fmu"
    assert receipt == ArtifactReceipt(
        kind="fmu", path=expected, identity="Generator"
    )
    assert receipt.path.is_file()
    assert len(calls) == 1
    emitted_spec, emitted_target = calls[0]
    assert isinstance(emitted_spec, ModelSpec)
    assert emitted_spec.name == "Generator"
    assert emitted_target == expected


def test_registry_selects_the_builder_by_predicate_and_override() -> None:
    architecture, part = _generator_architecture()
    node = BuildNode(key="Generator", part_def=part, scope=BuildScope.LEAF)
    claimed = SysmlFmuBuilder(
        "claimed",
        lambda candidate, arch: candidate.name == "Generator",
        lambda spec, target: target,
    )
    fallback = SysmlFmuBuilder(
        "fallback",
        lambda candidate, arch: False,
        lambda spec, target: target,
    )
    registry = BuilderRegistry()
    registry.register(claimed)
    registry.register(fallback)

    assert registry.select(node, architecture) is claimed
    assert (
        registry.select(
            node, architecture, producer_config={"Generator": "fallback"}
        )
        is fallback
    )
