"""The trusted-source honest models send the state the declaration declares.

The four BB84 signals are Alice's conditional states of ``|Phi^+>`` under her
packaged measurement, and equally of ``|Phi^->`` with her two X elements
exchanged: a Pauli Z on her half, absorbed into her measurement. The two
documents describe ONE source, so a model that applies its channel to the
declared state gives them one honest law, and one that assumed ``|Phi^+>``
would put every X-basis round of the second in ``err``.
"""

from __future__ import annotations

import copy
from fractions import Fraction as F
from pathlib import Path
from typing import Any

import pytest
from instances.common.errors import OpticalModelError
from instances.common.honest.depolarized_bell_pair import (
    HonestModelError,
    depolarize,
)
from instances.common.honest.depolarized_bell_pair import (
    honest_distribution as qubit_distribution,
)
from instances.common.honest.interface import declared_source_state
from instances.common.honest.single_photon_loss_depolarizing import (
    honest_distribution as optical_distribution,
)
from instances.common.honest.single_photon_loss_depolarizing import one_photon_state
from instances.declared import load
from instances.declared.reader import parse_text
from tests.support.bell_states import PHI_MINUS, PHI_PLUS

from certiqs_key.foundations.exact import equal, matrix
from certiqs_key.protocol_compiler import CandidateDeclaration

ROOT = Path(__file__).resolve().parents[2]
HALF = "1/2"
PLUS = {"matrix": [[HALF, HALF], [HALF, HALF]]}
MINUS = {"matrix": [[HALF, "-1/2"], ["-1/2", HALF]]}


def _document(instance: str, *, minus: bool) -> Any:
    path = ROOT / "instances" / instance / "protocol.yaml"
    tree: dict[str, Any] = copy.deepcopy(
        parse_text(path.read_text(encoding="utf-8"), syntax="yaml")
    )
    name = f"{instance}_phi_{'minus' if minus else 'plus'}"
    tree["identity"] = {
        "id": name, "title": "One source, two certificates", "summary": "A test.",
        "record_label": f"declared.{name}",
    }
    for station in tree["stations"]:
        station.pop("declared_by", None)  # a packaged template's alone
    if minus:
        source = tree["source"]
        source["certificate"]["psi"] = {
            "outer": {"vector": [1, 0, 0, -1], "squared_norm": 2}
        }
        source["alice"]["choice_family"]["conditional_elements"] = {
            "Z": {
                "0": {"matrix": [[1, 0], [0, 0]]},
                "1": {"matrix": [[0, 0], [0, 1]]},
            },
            "X": {"0": MINUS, "1": PLUS},
        }
    return load(tree)


def _prepared(instance: str, model: dict[str, F], *, minus: bool) -> Any:
    surface = _document(instance, minus=minus)
    return surface.preparation(surface.default_config(model=model))


def _law(declaration: CandidateDeclaration, model: dict[str, F]) -> dict[str, F]:
    if "transmittance" in model:
        return optical_distribution(declaration, **model, cutoff=1)
    return qubit_distribution(declaration, **model)


@pytest.mark.parametrize(
    ("instance", "model"),
    [
        ("bb84", {"qber": F(0)}),
        ("bb84", {"qber": F(1, 50)}),
        ("optical_bb84", {"qber": F(0), "transmittance": F(1)}),
        ("optical_bb84", {"qber": F(1, 50), "transmittance": F(1, 2)}),
    ],
)
def test_one_source_written_two_ways_has_one_honest_law(
    instance: str, model: dict[str, F]
) -> None:
    plus, minus = (_prepared(instance, model, minus=m) for m in (False, True))
    assert equal(declared_source_state(plus.declaration), PHI_PLUS)
    assert equal(declared_source_state(minus.declaration), PHI_MINUS)
    assert dict(minus.raw_joint_distribution) == dict(plus.raw_joint_distribution)
    law = _law(minus.declaration, model)
    assert law == _law(plus.declaration, model)
    assert law["ok"] > 0
    # Q is the single-basis error parameter: err / (ok + err) = Q, by hand.
    assert law["err"] == model["qber"] * (law["ok"] + law["err"])


def test_the_channel_keeps_alices_marginal_of_a_source_that_is_no_bell_state() -> None:
    """``v Psi + (1 - v) tau_A (x) 1/2`` at ``Psi = |0><0| (x) |0><0|``, by hand."""
    product = matrix(((1, 0, 0, 0), (0, 0, 0, 0), (0, 0, 0, 0), (0, 0, 0, 0)))
    expected = matrix(
        ((F(3, 4), 0, 0, 0), (0, F(1, 4), 0, 0), (0, 0, 0, 0), (0, 0, 0, 0))
    )
    assert equal(depolarize(product, F(1, 2)), expected)


def test_the_one_photon_block_exchanges_h_and_v() -> None:
    """``|0>_A |H>`` is index 0 of the qubit basis and index 1 of ``[|V>, |H>]``."""
    product = matrix(((1, 0, 0, 0), (0, 0, 0, 0), (0, 0, 0, 0), (0, 0, 0, 0)))
    assert equal(
        one_photon_state(product),
        matrix(((0, 0, 0, 0), (0, 1, 0, 0), (0, 0, 0, 0), (0, 0, 0, 0))),
    )


def _without_certificate(declaration: CandidateDeclaration) -> CandidateDeclaration:
    from dataclasses import replace

    return replace(declaration, source_replacement_license=None)


def test_a_declaration_that_states_no_source_state_is_refused() -> None:
    qubit = _prepared("bb84", {"qber": F(0)}, minus=False).declaration
    with pytest.raises(HonestModelError, match="carries none"):
        qubit_distribution(_without_certificate(qubit), F(0))
    optical = _prepared(
        "optical_bb84", {"qber": F(0), "transmittance": F(1)}, minus=False
    ).declaration
    with pytest.raises(OpticalModelError, match="carries none"):
        optical_distribution(
            _without_certificate(optical), qber=F(0), transmittance=F(1), cutoff=1
        )
