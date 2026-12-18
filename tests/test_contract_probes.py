"""Live outcomes for the repository register's subprocess probes.

A temporary change to a probe script output fails
`test_every_declared_probe_matches_its_expectation`; a temporary change to
`policy.derive_verdict` fails
`test_each_precedence_condition_alone_changes_the_verdict`.
"""

import pytest
from contract_ratification import model

_PROBE_IDS = (
    "PRB-SCOPE-MODULE",
    "PRB-SCOPE-DICT",
    "PRB-SCOPE-MP-FORK",
    "PRB-INPUT-STDIN-GUARD",
    "PRB-INPUT-STDIN-RACE",
    "PRB-INPUT-CHILD-NULL",
    "PRB-INPUT-CHILD-INHERIT",
    "PRB-CTL-BUILTIN-EXIT",
    "PRB-FINAL-EXIT-STATUS",
    "PRB-FINAL-END-STATUS",
    "PRB-FINAL-INTERRUPT",
    "PRB-FINAL-SIGPIPE-DEFAULT",
    "PRB-FINAL-SIGPIPE-IGNORED",
)
"""Every probe the repository register declares."""


@pytest.mark.parametrize("probe_id", _PROBE_IDS)
def test_every_declared_probe_matches_its_expectation(
    contract_probe_register: model.Register,
    contract_live_outcomes: dict[str, model.ProbeOutcome],
    probe_id: str,
) -> None:
    """Every live probe outcome matches its declared expectation."""
    probes = {probe.id: probe for probe in contract_probe_register.probes}
    assert set(probes) == set(_PROBE_IDS), "the register declares the listed probes"
    probe = probes[probe_id]
    outcome = contract_live_outcomes.get(probe_id)
    assert outcome is not None, f"{probe_id} has no observed outcome"
    assert not outcome.timed_out, f"{probe_id} timed out"
    assert outcome.exit_status == probe.expected_status, (
        f"{probe_id}: status {outcome.exit_status} != {probe.expected_status}"
    )
    if probe.expected_stdout_prefix:
        assert outcome.stdout.startswith(probe.expected_stdout), (
            f"{probe_id}: {outcome.stdout!r} lacks prefix {probe.expected_stdout!r}"
        )
    else:
        assert outcome.stdout == probe.expected_stdout, (
            f"{probe_id}: {outcome.stdout!r} != {probe.expected_stdout!r}"
        )


def test_witness_and_control_probe_outcomes_differ(
    contract_probe_register: model.Register,
    contract_live_outcomes: dict[str, model.ProbeOutcome],
) -> None:
    """Every declared control outcome differs from its witness outcome."""
    probes = {probe.id: probe for probe in contract_probe_register.probes}
    pairs = [
        (control, probes[control.pairs_with])
        for control in contract_probe_register.probes
        if control.role is model.ProbeRole.CONTROL
    ]
    assert pairs, "the register must declare control pairs"
    for control, witness in pairs:
        assert (
            contract_live_outcomes[control.id] != contract_live_outcomes[witness.id]
        ), f"{control.id} must differ from {witness.id}"
