"""Contract: the public architecture load is eager, once, and export-stable.

``load_architecture`` supplies caller roots followed by every bundled vocabulary
root in one low-level load. The conditional ``load_with_*`` helpers remain
separate. Export selection ignores the otherwise unused bundled interop role so
eager definitions do not change a model's implicit export unit.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from pycps_sysml_definitions import include_roots

from pyfmi_sysml import (
    fmu_units,
    load_architecture,
    parse,
    resolve_system,
    to_reduction,
)

pytestmark = pytest.mark.sysml

_CORE_ONLY = """package CoreOnly {
  private import PysspCore::*;

  port def Signal {
    attribute value : Real;
  }

  part def Leaf :> FmuModel {
    out port y : Signal;
  }
}
"""

_INTEROP_ONLY = """package InteropOnly {
  private import PyfmiInterop::*;

  port def Signal {
    attribute value : Real;
  }

  part def Leaf :> FmuInterop {
    out port y : Signal;
  }
}
"""

_BOTH = """package Both {
  private import PysspCore::*;
  private import PyfmiInterop::*;

  port def Signal {
    attribute value : Real;
  }

  part def Leaf :> FmuInterop {
    out port y : Signal;
  }
}
"""

_NEITHER = """package Plain {
  port def Signal {
    attribute value : Real;
  }

  part def Leaf {
    out port y : Signal;
  }

  part def System {
    part leaf : Leaf;
  }
}
"""


def _write(tmp_path: Path, text: str) -> Path:
    source = tmp_path / "model.sysml"
    source.write_text(text, encoding="utf-8")
    return source


@pytest.mark.unit
def test_load_architecture_loads_once_with_ordered_deduplicated_roots(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import pycps_sysml

    caller = tmp_path / "library.sysml"
    caller_alias = tmp_path / "nested" / ".." / caller.name
    bundled = include_roots()
    loaded = object()
    calls: list[tuple[object, tuple[Path, ...]]] = []

    def load(source, *roots):
        calls.append((source, roots))
        return loaded

    monkeypatch.setattr(pycps_sysml, "load", load)

    result = load_architecture(
        "model.sysml", includes=(bundled[1], caller, caller_alias)
    )

    assert result is loaded
    assert calls == [
        (
            "model.sysml",
            (
                bundled[1].resolve(),
                caller.resolve(),
                bundled[0].resolve(),
                bundled[2].resolve(),
            ),
        )
    ]


@pytest.mark.unit
def test_load_architecture_can_omit_bundled_definition_roots(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import pycps_sysml

    caller = tmp_path / "library.sysml"
    loaded = object()
    calls: list[tuple[object, tuple[Path, ...]]] = []

    def load(source, *roots):
        calls.append((source, roots))
        return loaded

    monkeypatch.setattr(pycps_sysml, "load", load)

    result = load_architecture(
        "model.sysml", includes=(caller,), core_definitions=False
    )

    assert result is loaded
    assert calls == [("model.sysml", (caller,))]


@pytest.mark.unit
def test_pysspcore_root_is_supplied_when_imported(tmp_path: Path) -> None:
    """``:> FmuModel`` resolves with no root passed by the caller."""
    source = _write(tmp_path, _CORE_ONLY)

    parsed = parse(source)
    architecture = load_architecture(source)

    assert parsed.unit == "Leaf"
    assert [definition.name for definition in fmu_units(architecture)] == ["Leaf"]


@pytest.mark.unit
def test_pyfmiinterop_root_is_supplied_when_imported(tmp_path: Path) -> None:
    source = _write(tmp_path, _INTEROP_ONLY)

    architecture = load_architecture(source)

    assert "PyfmiInterop::FmuInterop" in architecture.part_definitions
    assert [definition.name for definition in fmu_units(architecture)] == ["Leaf"]


@pytest.mark.unit
def test_both_roots_are_supplied_when_both_are_imported(tmp_path: Path) -> None:
    source = _write(tmp_path, _BOTH)

    parsed = parse(source)
    architecture = load_architecture(source)

    assert parsed.unit == "Leaf"
    assert "PysspCore::FmuModel" in architecture.part_definitions
    assert "PyfmiInterop::FmuInterop" in architecture.part_definitions


@pytest.mark.unit
def test_an_import_free_model_keeps_the_export_unit(tmp_path: Path) -> None:
    """Eager roots do not replace the direct parse's component or identity."""
    pycps = pytest.importorskip("pycps_sysml")
    source = _write(tmp_path, _NEITHER)

    before = to_reduction(pycps.load(source))
    architecture = load_architecture(source)
    after = to_reduction(architecture)

    assert "PyfmiInterop::FmuInterop" in architecture.part_definitions
    assert fmu_units(architecture) == []
    assert after.component == before.component
    assert after.identity == before.identity


@pytest.mark.unit
def test_directly_imported_fmuinterop_remains_an_export_unit(
    tmp_path: Path,
) -> None:
    source = _write(
        tmp_path,
        """package DirectInterop {
  private import PyfmiInterop::*;
}
""",
    )

    architecture = load_architecture(source)
    reduction = to_reduction(architecture)

    assert [architecture.stored_key(unit) for unit in fmu_units(architecture)] == [
        "PyfmiInterop::FmuInterop"
    ]
    assert reduction.component.name == "FmuInterop"
    assert reduction.identity.model_name == "FmuInterop"
    assert resolve_system(architecture, "FmuInterop").name == "FmuInterop"
