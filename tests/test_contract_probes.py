"""Live outcomes for the repository register's subprocess probes.

A temporary change to a probe script output fails
`test_every_declared_probe_matches_its_expectation`; a temporary change to
`policy.derive_verdict` fails
`test_each_precedence_condition_alone_changes_the_verdict`.
"""

import dataclasses
import pathlib

import pytest
from contract_ratification import model, policy, probe_outcomes
from contract_ratification.adapters import repository_evidence

REPOSITORY_ROOT = pathlib.Path(__file__).resolve().parents[1]
"""The checkout root, where the evidence index reads documents and corpus jobs."""
type _SkipFixture = tuple[
    model.Probe, model.Register, model.EvidenceIndex, dict[str, model.ProbeOutcome]
]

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
    if outcome.skipped_reason:
        pytest.skip(f"{probe_id}: {outcome.skipped_reason}")
    assert probe_outcomes.outcome_matches(probe, outcome), (
        f"{probe_id}: {outcome!r} does not satisfy {probe!r}"
    )


def _observed_pair_differs(
    control: model.Probe,
    witness: model.Probe,
    outcomes: dict[str, model.ProbeOutcome],
) -> bool:
    """Assert one control/witness pair differs or is a matching skip.

    Returns
    -------
    bool
        Whether the pair produced an observed, non-skipped comparison.
    """
    control_outcome = outcomes[control.id]
    witness_outcome = outcomes[witness.id]
    if control_outcome.skipped_reason or witness_outcome.skipped_reason:
        assert control_outcome.skipped_reason == witness_outcome.skipped_reason, (
            f"{control.id} and {witness.id} must skip together"
        )
        return False
    assert control_outcome != witness_outcome, (
        f"{control.id} must differ from {witness.id}"
    )
    return True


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
    results = [
        _observed_pair_differs(control, witness, contract_live_outcomes)
        for control, witness in pairs
    ]
    observed = any(results)
    assert observed or all(
        contract_live_outcomes[control.id].skipped_reason
        and contract_live_outcomes[witness.id].skipped_reason
        for control, witness in pairs
    ), "every control pair must be an explicit skip"


def test_control_count_expectation_accepts_only_a_smaller_count(
    contract_probe_register: model.Register,
) -> None:
    """The child-input control accepts a newline-terminated integer below three."""
    probe = next(
        item
        for item in contract_probe_register.probes
        if item.id == "PRB-INPUT-CHILD-INHERIT"
    )
    for value in (0, 1, 2):
        outcome = model.ProbeOutcome(stdout=f"driver records: {value}\n", exit_status=0)
        assert probe_outcomes.outcome_matches(probe, outcome), (
            f"count {value} is below three"
        )
    for stdout in (
        "driver records: 3\n",
        "driver records: 10\n",
        "driver records: x\n",
        "driver records: 2",
    ):
        outcome = model.ProbeOutcome(stdout=stdout, exit_status=0)
        assert not probe_outcomes.outcome_matches(probe, outcome), stdout


def test_sigpipe_expectations_check_stderr(
    contract_probe_register: model.Register,
) -> None:
    """The SIGPIPE witness requires empty stderr and the control its message."""
    probes = {item.id: item for item in contract_probe_register.probes}
    witness = probes["PRB-FINAL-SIGPIPE-DEFAULT"]
    assert probe_outcomes.outcome_matches(
        witness, model.ProbeOutcome(stdout="", stderr="", exit_status=-13)
    ), "the witness requires empty standard error"
    assert not probe_outcomes.outcome_matches(
        witness,
        model.ProbeOutcome(stdout="", stderr="warning\n", exit_status=-13),
    ), "unexpected standard error fails the witness"
    control = probes["PRB-FINAL-SIGPIPE-IGNORED"]
    assert probe_outcomes.outcome_matches(
        control,
        model.ProbeOutcome(
            stdout="",
            stderr="Exception ignored in: <_io.TextIOWrapper>\n",
            exit_status=120,
        ),
    ), "the control accepts its Exception ignored message"
    assert not probe_outcomes.outcome_matches(
        control,
        model.ProbeOutcome(stdout="", stderr="other\n", exit_status=120),
    ), "a different standard error fails the control"


def test_audit_rejects_an_observed_control_matching_its_witness(
    contract_probe_register: model.Register,
    contract_live_outcomes: dict[str, model.ProbeOutcome],
) -> None:
    """Equal observed outcomes are vacuous even when expectations differ."""
    outcomes = dict(contract_live_outcomes)
    identical = model.ProbeOutcome(stdout="driver records: 3\n", exit_status=0)
    outcomes["PRB-INPUT-CHILD-NULL"] = identical
    outcomes["PRB-INPUT-CHILD-INHERIT"] = identical
    evidence = repository_evidence.build_evidence(REPOSITORY_ROOT, outcomes)
    report = policy.audit_register(contract_probe_register, evidence)
    why = f"equal control and witness outcomes must fail: {report.findings}"
    assert report.verdict is model.RatificationVerdict.REVISE_EVIDENCE, why
    assert any(
        item.subject == "PRB-INPUT-CHILD-INHERIT"
        and "control observed outcome equals its witness outcome" in item.message
        for item in report.findings
    ), why


def _declared_skip_fixture(
    register: model.Register,
    live_outcomes: dict[str, model.ProbeOutcome],
) -> _SkipFixture:
    """Return a register, evidence, and outcomes with one declared skip.

    Returns
    -------
    _SkipFixture
        The original probe, amended register, evidence, and outcomes.
    """
    original = next(item for item in register.probes if item.id == "PRB-SCOPE-MODULE")
    reason = "POSIX-only host behaviour"
    skipped = dataclasses.replace(
        original,
        platform=model.PlatformRequirement.POSIX,
        skip_reason=reason,
    )
    declared = dataclasses.replace(
        register,
        probes=tuple(
            skipped if item.id == original.id else item for item in register.probes
        ),
    )
    outcomes = dict(live_outcomes)
    outcomes[original.id] = model.ProbeOutcome(
        stdout="", exit_status=0, skipped_reason=reason
    )
    evidence = repository_evidence.build_evidence(REPOSITORY_ROOT, outcomes)
    return original, declared, evidence, outcomes


def test_audit_accepts_a_declared_non_posix_skip(
    contract_probe_register: model.Register,
    contract_live_outcomes: dict[str, model.ProbeOutcome],
) -> None:
    """A declared POSIX skip is accepted; undeclared or mismatched skips fail."""
    original, declared, evidence, outcomes = _declared_skip_fixture(
        contract_probe_register, contract_live_outcomes
    )
    clean = policy.audit_register(declared, evidence)
    why = f"a declared skip must audit clean: {clean.findings}"
    assert clean.verdict is model.RatificationVerdict.RATIFIED, why
    assert not clean.findings, why
    undeclared = policy.audit_register(contract_probe_register, evidence)
    assert undeclared.verdict is model.RatificationVerdict.REVISE_EVIDENCE, (
        undeclared.findings
    )
    assert any(
        item.subject == original.id and item.kind is model.FindingKind.EVIDENCE
        for item in undeclared.findings
    ), undeclared.findings
    wrong_reason = dict(outcomes)
    wrong_reason[original.id] = model.ProbeOutcome(
        stdout="", exit_status=0, skipped_reason="different reason"
    )
    mismatch = policy.audit_register(
        declared, repository_evidence.build_evidence(REPOSITORY_ROOT, wrong_reason)
    )
    assert mismatch.verdict is model.RatificationVerdict.REVISE_EVIDENCE, (
        mismatch.findings
    )
    assert any(item.subject == original.id for item in mismatch.findings), (
        mismatch.findings
    )
