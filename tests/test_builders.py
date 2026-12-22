"""Concrete producer builders: ids, markers, options, and producer plumbing.

Each wrapper is exercised against a small SysML architecture that carries all
five markers. Real packaging is used for CSV with a fake runtime library;
interop, scenario, RPR, and me_to_cs delegate through monkeypatched producer
seams so the build plumbing is tested without native or external toolchains.
"""

from __future__ import annotations

import ast
import importlib
import json
import sys
import tomllib
import zipfile
from pathlib import Path

import pytest

from pycps_build import (
    ArtifactReceipt,
    BuildContext,
    BuildNode,
    BuildScope,
    Builder,
    BuilderRegistry,
)
from pyfmi_interop import BuildConfig, Compilation
import pyfmi_interop
from pyfmi_sysml import (
    CSV_BUILDER_ID,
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
    load_architecture,
)
from pyfmi_sysml import builders as builders_module
from pyfmi_sysml.builders import me_to_cs as me_to_cs_module

pytestmark = pytest.mark.unit

MODEL = """package Builders {
  private import ScalarValues::*;
  private import PysspCore::*;
  private import PyfmiProducers::*;

  part def FmuInterop :> FmuModel;
  part def MeToCsComponent;
  part def RprEntity :> FmuModel;
  attribute def RprContract;

  port def Signal {
    attribute value : Real;
  }

  part def PlainLeaf :> FmuModel {
    out port y : Signal;
  }

  part def InteropLeaf :> FmuInterop {
    out port y : Signal;
  }

  part def InteropDerived :> InteropLeaf;

  part def CsvLeaf :> CsvComponent {
    out port y : Signal;
  }

  part def CsvDerived :> CsvLeaf;

  part def ScenarioLeaf :> ScenarioComponent {
    out port y : Signal;
  }

  part def MeToCsLeaf :> MeToCsComponent, FmuModel {
    out port y : Signal;
  }

  part def RprAlias :> RprEntity {
    out port y : Signal;
  }

  part def ContractLeaf :> FmuModel {
    attribute rpr_contract : RprContract;
    out port y : Signal;
  }

  part def Composite :> SspModel {
    part leaf : PlainLeaf;
  }
}
"""

EXPECTED_ENTRY_POINTS = {
    "fmu": "pyfmi_sysml.builders.fmu:FmuBuilder",
    "interop": "pyfmi_sysml.builders.interop:InteropBuilder",
    "rpr": "pyfmi_sysml.builders.rpr:RprBuilder",
    "csv": "pyfmi_sysml.builders.csv:CsvBuilder",
    "scenario": "pyfmi_sysml.builders.scenario:ScenarioBuilder",
    "me_to_cs": "pyfmi_sysml.builders.me_to_cs:MeToCsBuilder",
}

TOP_LEVEL_FORBIDDEN = (
    "pycps_sysml",
    "pyfmi_interop",
    "pyfmi_rpr",
    "pyfmi_csv",
    "pyfmi_scenario",
    "cs_fmu_packager",
)


def _load_model(tmp_path: Path):
    source = tmp_path / "builders.sysml"
    source.write_text(MODEL, encoding="utf-8")
    architecture = load_architecture(source)
    return architecture, source


def _node(
    architecture, name: str, scope: BuildScope = BuildScope.LEAF
) -> BuildNode:
    part = architecture.get_part_def(name)
    return BuildNode(
        key=architecture.stored_key(part), part_def=part, scope=scope
    )


def _context(
    architecture,
    source: Path,
    output_dir: Path,
    builder_options=None,
    fmu_root: Path | None = None,
) -> BuildContext:
    return BuildContext(
        architecture=architecture,
        composition="Composite",
        output_dir=output_dir,
        architecture_path=source,
        builder_options=builder_options or {},
        fmu_root=fmu_root,
    )


def _write_fmu(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("modelDescription.xml", "<fmiModelDescription/>")


def _ensure_pyfmi_csv(monkeypatch: pytest.MonkeyPatch) -> None:
    try:
        importlib.import_module("pyfmi_csv.packaging")
        return
    except ModuleNotFoundError as error:
        if not (error.name or "").startswith("pyfmi_csv"):
            raise
    sibling = Path(__file__).resolve().parents[2] / "pyfmi_csv" / "src"
    if not (sibling / "pyfmi_csv").is_dir():
        pytest.skip("pyfmi_csv is not installed and the sibling checkout is absent")
    monkeypatch.syspath_prepend(str(sibling))


@pytest.mark.parametrize(
    ("builder_cls", "builder_id", "marked"),
    [
        (
            InteropBuilder,
            INTEROP_BUILDER_ID,
            ("InteropLeaf", "InteropDerived"),
        ),
        (
            RprBuilder,
            RPR_BUILDER_ID,
            ("RprEntity", "RprAlias", "ContractLeaf"),
        ),
        (
            CsvBuilder,
            CSV_BUILDER_ID,
            ("CsvLeaf", "CsvDerived"),
        ),
        (
            ScenarioBuilder,
            SCENARIO_BUILDER_ID,
            ("ScenarioLeaf",),
        ),
        (
            MeToCsBuilder,
            ME_TO_CS_BUILDER_ID,
            ("MeToCsLeaf",),
        ),
    ],
)
def test_builder_id_and_marker_predicate(
    tmp_path: Path, builder_cls, builder_id: str, marked: tuple[str, ...]
) -> None:
    architecture, _ = _load_model(tmp_path)
    builder = builder_cls()

    assert isinstance(builder, Builder)
    assert builder.id == builder_id
    for name in marked:
        assert builder.handles(architecture.get_part_def(name), architecture), name
    assert not builder.handles(
        architecture.get_part_def("PlainLeaf"), architecture
    )


def test_builders_source_has_no_top_level_producer_or_dialect_imports() -> None:
    package = Path(builders_module.__file__).parent
    leaked: list[str] = []
    for path in sorted(package.glob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        imported: list[str] = []
        for node in tree.body:
            if isinstance(node, ast.Import):
                imported.extend(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.append(node.module)
        leaked.extend(
            name
            for name in imported
            if name.split(".")[0] in TOP_LEVEL_FORBIDDEN
        )
    assert not leaked


def test_pyproject_declares_builder_entry_points() -> None:
    pyproject = Path(__file__).resolve().parents[1] / "pyproject.toml"
    data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
    entry_points = data["project"]["entry-points"]["pyssp.builders"]

    assert entry_points == EXPECTED_ENTRY_POINTS
    assert "ssp" not in entry_points
    for builder_id, target in entry_points.items():
        module_name, class_name = target.split(":")
        builder_cls = getattr(importlib.import_module(module_name), class_name)
        builder = builder_cls()
        assert isinstance(builder, Builder)
        assert builder.id == builder_id


def test_interop_builder_delegates_to_compile_model(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    architecture, source = _load_model(tmp_path)
    output_dir = tmp_path / "out"
    target = output_dir / "InteropLeaf.fmu"
    calls: list[tuple[object, Path, Path, object]] = []

    def fake_compile_model(spec, *, out_dir, out_fmu, config=None):
        out_dir = Path(out_dir)
        out_fmu = Path(out_fmu)
        out_dir.mkdir(parents=True, exist_ok=True)
        out_fmu.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(out_fmu, "w") as archive:
            archive.writestr(
                "modelDescription.xml", "<fmiModelDescription/>"
            )
        calls.append((spec, out_dir, out_fmu, config))
        return Compilation(
            sources=out_dir, library=out_dir / "lib.so", fmu=out_fmu
        )

    monkeypatch.setattr(
        pyfmi_interop, "compile_model", fake_compile_model
    )
    context = _context(
        architecture,
        source,
        output_dir,
        builder_options={
            "InteropLeaf": {"serialization": "packed"},
            "Other": {"serialization": "opaque"},
        },
    )

    receipt = InteropBuilder().build(_node(architecture, "InteropLeaf"), context)

    assert receipt == ArtifactReceipt(
        kind="fmu", path=target, identity="InteropLeaf"
    )
    assert target.is_file()
    with zipfile.ZipFile(target) as archive:
        assert "modelDescription.xml" in archive.namelist()
    assert len(calls) == 1
    spec, out_dir, out_fmu, config = calls[0]
    assert spec.name == "InteropLeaf"
    assert out_dir == output_dir / "InteropLeaf_model"
    assert out_dir.is_dir()
    assert out_fmu == target
    assert isinstance(config, BuildConfig)
    assert config.serialization == "packed"


def test_interop_builder_rejects_an_fmu_without_model_description(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    architecture, source = _load_model(tmp_path)
    output_dir = tmp_path / "out"

    def fake_compile_model(spec, *, out_dir, out_fmu):
        out_dir = Path(out_dir)
        out_fmu = Path(out_fmu)
        out_dir.mkdir(parents=True, exist_ok=True)
        out_fmu.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(out_fmu, "w") as archive:
            archive.writestr("unrelated.txt", "x")
        return Compilation(
            sources=out_dir, library=out_dir / "lib.so", fmu=out_fmu
        )

    monkeypatch.setattr(
        pyfmi_interop, "compile_model", fake_compile_model
    )

    with pytest.raises(ValueError, match="modelDescription.xml"):
        InteropBuilder().build(
            _node(architecture, "InteropLeaf"),
            _context(architecture, source, output_dir),
        )


def test_rpr_builder_moves_built_fmu_and_forwards_options(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    pyfmi_rpr = pytest.importorskip("pyfmi_rpr")
    architecture, source = _load_model(tmp_path)
    output_dir = tmp_path / "out"
    target = output_dir / "RprAlias.fmu"
    calls: list[dict[str, object]] = []

    def fake_build_entity_fmu(
        out_dir,
        *,
        name=None,
        step_size_s=None,
        frame_mode="identity",
        package=True,
    ):
        path = Path(out_dir) / f"{name or 'RprEntity'}.fmu"
        path.parent.mkdir(parents=True, exist_ok=True)
        _write_fmu(path)
        calls.append(
            {
                "out_dir": Path(out_dir),
                "name": name,
                "step_size_s": step_size_s,
                "frame_mode": frame_mode,
                "package": package,
            }
        )
        return path

    monkeypatch.setattr(
        pyfmi_rpr, "build_entity_fmu", fake_build_entity_fmu
    )
    context = _context(
        architecture,
        source,
        output_dir,
        builder_options={
            "RprAlias": {"step_size_s": 0.01, "frame_mode": "exact"}
        },
    )

    receipt = RprBuilder().build(_node(architecture, "RprAlias"), context)

    assert receipt == ArtifactReceipt(
        kind="fmu", path=target, identity="RprAlias"
    )
    assert zipfile.is_zipfile(target)
    assert len(calls) == 1
    assert calls[0]["name"] == "RprAlias"
    assert calls[0]["step_size_s"] == 0.01
    assert calls[0]["frame_mode"] == "exact"
    assert calls[0]["package"] is True
    assert calls[0]["out_dir"].parent == target.parent
    assert not calls[0]["out_dir"].exists()


def test_csv_builder_packages_with_relative_path_and_options(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _ensure_pyfmi_csv(monkeypatch)
    architecture, source = _load_model(tmp_path)
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    (data_dir / "signals.csv").write_text(
        "time,temperature,count:Integer\n0,1,2\n", encoding="utf-8"
    )
    runtime_library = tmp_path / "fake_runtime.so"
    runtime_library.write_bytes(b"fake runtime")
    output_dir = tmp_path / "out"
    target = output_dir / "CsvLeaf.fmu"
    context = _context(
        architecture,
        source,
        output_dir,
        builder_options={
            "Other": {"csv_path": "missing.csv"},
            "CsvLeaf": {
                "csv_path": "data/signals.csv",
                "model_name": "CsvDemo",
                "csv_path_parameter": "source_csv",
                "runtime_library": str(runtime_library),
            },
        },
    )

    receipt = CsvBuilder().build(_node(architecture, "CsvLeaf"), context)

    assert receipt == ArtifactReceipt(
        kind="fmu", path=target, identity="CsvLeaf"
    )
    with zipfile.ZipFile(target) as archive:
        names = set(archive.namelist())
        manifest = json.loads(
            archive.read("resources/model.json").decode("utf-8")
        )
    assert "modelDescription.xml" in names
    assert "resources/data/signals.csv" in names
    assert any(
        name.startswith("binaries/") and "CsvDemo" in name for name in names
    )
    assert manifest["modelName"] == "CsvDemo"
    assert manifest["csvPathParameter"] == "source_csv"


def test_scenario_builder_delegates_with_path_and_options(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    scenario_packaging = pytest.importorskip("pyfmi_scenario.packaging")
    architecture, source = _load_model(tmp_path)
    output_dir = tmp_path / "out"
    target = output_dir / "ScenarioLeaf.fmu"
    keep_dir = tmp_path / "keep"
    calls: list[tuple[object, Path, object, object, object]] = []

    def fake_package_scenario(
        scenario, output, *, guid=None, keep_build_dir=None, cmake_extra=None
    ):
        calls.append(
            (scenario, Path(output), guid, keep_build_dir, cmake_extra)
        )
        _write_fmu(Path(output))
        return Path(output)

    monkeypatch.setattr(
        scenario_packaging, "package_scenario", fake_package_scenario
    )
    context = _context(
        architecture,
        source,
        output_dir,
        builder_options={
            "ScenarioLeaf": {
                "scenario_path": "scenarios/input.scn",
                "guid": "{1234}",
                "keep_build_dir": str(keep_dir),
                "cmake_extra": ["-G", "Ninja"],
            }
        },
    )

    receipt = ScenarioBuilder().build(
        _node(architecture, "ScenarioLeaf"), context
    )

    assert receipt == ArtifactReceipt(
        kind="fmu", path=target, identity="ScenarioLeaf"
    )
    assert zipfile.is_zipfile(target)
    assert len(calls) == 1
    scenario, output, guid, keep_build_dir, cmake_extra = calls[0]
    assert isinstance(scenario, Path)
    assert scenario == tmp_path / "scenarios" / "input.scn"
    assert output == target
    assert guid == "{1234}"
    assert keep_build_dir == str(keep_dir)
    assert cmake_extra == ["-G", "Ninja"]


def test_me_to_cs_builder_invokes_the_cli(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    architecture, source = _load_model(tmp_path)
    output_dir = tmp_path / "out"
    target = output_dir / "MeToCsLeaf.fmu"
    calls: list[list[str]] = []

    def fake_run(command, *, capture_output, text, check):
        calls.append(list(command))
        _write_fmu(Path(target))
        return type(
            "Completed", (), {"returncode": 0, "stdout": "", "stderr": ""}
        )()

    monkeypatch.setattr(me_to_cs_module.subprocess, "run", fake_run)
    context = _context(
        architecture,
        source,
        output_dir,
        builder_options={
            "MeToCsLeaf": {
                "ssp_path": "packages/system.ssp",
                "vcpkg_root": "/opt/vcpkg",
                "step_size": 0.01,
                "verbose": True,
            }
        },
    )

    receipt = MeToCsBuilder().build(
        _node(architecture, "MeToCsLeaf"), context
    )

    assert receipt == ArtifactReceipt(
        kind="fmu", path=target, identity="MeToCsLeaf"
    )
    assert zipfile.is_zipfile(target)
    assert len(calls) == 1
    command = calls[0]
    assert command[:3] == [sys.executable, "-m", "cs_fmu_packager"]
    assert command[3] == str(tmp_path / "packages" / "system.ssp")
    assert command[4:6] == ["-o", str(target)]
    assert command[command.index("--vcpkg-root") + 1] == "/opt/vcpkg"
    assert command[command.index("--step-size") + 1] == "0.01"
    assert command[-1] == "--verbose"


@pytest.mark.parametrize(
    ("builder_cls", "part_name", "option"),
    [
        (CsvBuilder, "CsvLeaf", "csv_path"),
        (ScenarioBuilder, "ScenarioLeaf", "scenario_path"),
        (MeToCsBuilder, "MeToCsLeaf", "ssp_path"),
    ],
)
def test_missing_required_option_names_part_and_option(
    tmp_path: Path, builder_cls, part_name: str, option: str
) -> None:
    architecture, source = _load_model(tmp_path)
    context = _context(
        architecture,
        source,
        tmp_path / "out",
        builder_options={"Other": {option: "somewhere"}},
    )

    with pytest.raises(ValueError) as found:
        builder_cls().build(_node(architecture, part_name), context)

    message = str(found.value)
    assert part_name in message
    assert option in message


def test_builder_options_resolve_against_cwd_without_architecture_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _ensure_pyfmi_csv(monkeypatch)
    architecture, _ = _load_model(tmp_path)
    monkeypatch.chdir(tmp_path)
    (tmp_path / "data").mkdir()
    (tmp_path / "data/signals.csv").write_text(
        "time,temperature\n0,1\n", encoding="utf-8"
    )
    runtime_library = tmp_path / "fake_runtime.so"
    runtime_library.write_bytes(b"fake runtime")
    context = BuildContext(
        architecture=architecture,
        composition="Composite",
        output_dir=tmp_path / "out",
        architecture_path=None,
        builder_options={
            "CsvLeaf": {
                "csv_path": "data/signals.csv",
                "runtime_library": str(runtime_library),
            }
        },
    )

    receipt = CsvBuilder().build(_node(architecture, "CsvLeaf"), context)

    assert receipt.path == tmp_path / "out" / "CsvLeaf.fmu"
    assert receipt.path.is_file()


class _DummyBuilder:
    def __init__(self, builder_id: str) -> None:
        self.id = builder_id

    def rank(self, part, architecture):
        return None

    def handles(self, part, architecture) -> bool:
        return self.rank(part, architecture) is not None

    def build(self, node, context) -> ArtifactReceipt:
        raise AssertionError("selection must not build")


def test_registry_selects_builders_and_keeps_ssp_composite_only(
    tmp_path: Path,
) -> None:
    architecture, _ = _load_model(tmp_path)
    registry = BuilderRegistry()
    ssp = _DummyBuilder("ssp")
    registry.register(ssp)
    builders = {
        builder_cls().id: builder_cls()
        for builder_cls in (
            FmuBuilder,
            InteropBuilder,
            RprBuilder,
            CsvBuilder,
            ScenarioBuilder,
            MeToCsBuilder,
        )
    }
    for builder in builders.values():
        registry.register(builder)

    csv_node = _node(architecture, "CsvLeaf")
    assert registry.select(csv_node, architecture) is builders["csv"]
    assert (
        registry.select(
            csv_node,
            architecture,
            producer_config={"CsvLeaf": "rpr"},
        )
        is builders["rpr"]
    )

    plain_node = _node(architecture, "PlainLeaf")
    assert registry.select(plain_node, architecture) is builders["fmu"]

    composite_node = _node(architecture, "Composite", BuildScope.COMPOSITE)
    assert registry.select(composite_node, architecture) is ssp


def test_fmu_builder_ranks_behind_producer_markers(
    tmp_path: Path,
) -> None:
    architecture, _ = _load_model(tmp_path)
    csv = CsvBuilder()
    fmu = FmuBuilder()

    csv_leaf = architecture.get_part_def("CsvLeaf")
    plain_leaf = architecture.get_part_def("PlainLeaf")

    assert csv.rank(csv_leaf, architecture) < fmu.rank(csv_leaf, architecture)
    assert fmu.rank(plain_leaf, architecture) is not None


PREBUILT_MODEL = """package PrebuiltFmus {
  private import PysspCore::*;

  attribute def ZipFmuMetadata :> FmuMetadata {
    attribute source = "__FMU__";
    attribute implementation = "CoSimulation";
  }
  attribute def UnpackedFmuMetadata :> FmuMetadata {
    attribute source = "unpacked-fmu";
    attribute implementation = "CoSimulation";
  }
  attribute def MissingFmuMetadata :> FmuMetadata {
    attribute source = "missing.fmu";
    attribute implementation = "CoSimulation";
  }

  part def ZipLeaf :> FmuModel {
    attribute fmu_meta : ZipFmuMetadata;
  }
  part def UnpackedLeaf :> FmuModel {
    attribute fmu_meta : UnpackedFmuMetadata;
  }
  part def MissingLeaf :> FmuModel {
    attribute fmu_meta : MissingFmuMetadata;
  }
}
"""


def _prebuilt_model(tmp_path: Path):
    prebuilt = tmp_path / "prebuilt.fmu"
    _write_fmu(prebuilt)
    model = tmp_path / "prebuilt.sysml"
    model.write_text(
        PREBUILT_MODEL.replace("__FMU__", prebuilt.as_posix()),
        encoding="utf-8",
    )
    architecture = load_architecture(model)
    return architecture, model


def test_fmu_builder_validates_a_prebuilt_fmu_zip(
    tmp_path: Path,
) -> None:
    architecture, source = _prebuilt_model(tmp_path)
    context = _context(architecture, source, tmp_path / "out")

    receipt = FmuBuilder().build(
        _node(architecture, "ZipLeaf"), context
    )

    assert receipt == ArtifactReceipt(
        kind="fmu", path=tmp_path / "prebuilt.fmu", identity="ZipLeaf"
    )


def test_fmu_builder_validates_an_extracted_fmu_directory(
    tmp_path: Path,
) -> None:
    architecture, source = _prebuilt_model(tmp_path)
    unpacked = tmp_path / "unpacked-fmu"
    unpacked.mkdir()
    (unpacked / "modelDescription.xml").write_text(
        "<fmiModelDescription/>", encoding="utf-8"
    )
    context = _context(
        architecture, source, tmp_path / "out", fmu_root=tmp_path
    )

    receipt = FmuBuilder().build(
        _node(architecture, "UnpackedLeaf"), context
    )

    assert receipt.path == unpacked


def test_fmu_builder_rejects_relative_source_without_fmu_root(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    architecture, source = _prebuilt_model(tmp_path)
    unpacked = tmp_path / "unpacked-fmu"
    unpacked.mkdir()
    (unpacked / "modelDescription.xml").write_text(
        "<fmiModelDescription/>", encoding="utf-8"
    )
    monkeypatch.chdir(tmp_path)
    context = _context(architecture, source, tmp_path / "out")

    with pytest.raises(ValueError, match="fmu_root"):
        FmuBuilder().build(_node(architecture, "UnpackedLeaf"), context)


def test_fmu_builder_reports_missing_source_and_runtime_shape(
    tmp_path: Path,
) -> None:
    architecture, source = _prebuilt_model(tmp_path)
    context = _context(
        architecture, source, tmp_path / "out", fmu_root=tmp_path
    )
    with pytest.raises(FileNotFoundError, match="MissingLeaf"):
        FmuBuilder().build(_node(architecture, "MissingLeaf"), context)


def test_fmu_builder_rejects_non_fmu_zip(tmp_path: Path) -> None:
    architecture, source = _prebuilt_model(tmp_path)
    prebuilt = tmp_path / "prebuilt.fmu"
    prebuilt.write_text("not-a-fmu", encoding="utf-8")
    context = _context(architecture, source, tmp_path / "out")

    with pytest.raises(ValueError, match="not a ZIP archive"):
        FmuBuilder().build(_node(architecture, "ZipLeaf"), context)
