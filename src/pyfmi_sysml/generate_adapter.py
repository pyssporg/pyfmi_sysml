"""Artifact generation from an already parsed SysML model.

Generation never reloads the SysML source: every fact comes from the
:class:`~pyfmi_sysml.parse.ParsedModel` handle returned by
:func:`pyfmi_sysml.parse`.
"""

from __future__ import annotations

import json
from pathlib import Path

from pyfmi_interfaces import generate_model_description
from pyfmi_interop import model_from_dict
from pyfmi_interop.core import BuildConfig, generate_model
from pyfmi_interop.core.interfaces_bridge import reduction_for_model
from pyfmi_sysml.parse import ParsedModel

__all__ = ["generate_adapter"]


def generate_adapter(
    parsed: ParsedModel,
    out_dir: str | Path,
    config: BuildConfig | None = None,
) -> Path:
    """Write the generated model source tree from an already parsed model.

    The source is never reloaded: every fact comes from ``parsed.spec``, which
    was projected once from ``parsed.reduction``.  ``config`` supplies the
    serialization backend and the wire role; interop owns the generator and the
    FMI shell.  The FMI ``modelDescription.xml`` is written beside the tree
    through interop's reduction bridge, so the source directory is also the
    packaging input.
    """

    if not isinstance(parsed, ParsedModel):
        raise TypeError(
            "generate_adapter expects a ParsedModel, got "
            f"{type(parsed).__name__}; call parse() first"
        )
    options = config or BuildConfig()
    target = generate_model(parsed.spec, out_dir, options)
    generated = model_from_dict(
        json.loads((target / "model.json").read_text(encoding="utf-8"))
    )
    generate_model_description(
        reduction_for_model(generated),
        target,
        include_default_experiment=False,
    )
    return target
