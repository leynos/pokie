"""Behavioural scenarios for contract ratification.

Each defect scenario starts from the fixture register, which audits as
`ratified` against its stub evidence index, and applies exactly one defect.
"""

import dataclasses
import pathlib

import pytest
from contract_ratification import model, policy
from contract_ratification.adapters import (
    probe_runner,
    repository_evidence,
    toml_register,
)
from job_corpus.adapters import process_runner
from pytest_bdd import given, parsers, scenario, scenarios, then, when
from test_contract_ratification_policy import fixture_register, stub_evidence

REPOSITORY_ROOT = pathlib.Path(__file__).resolve().parents[1]
"""The checkout root, which the register and its documents live under."""

REGISTER_RELATIVE = pathlib.PurePosixPath("tests/contract_ratification/register.toml")
"""The repository register's path relative to the checkout root."""


@scenario("contract_ratification.feature", "Every contract area is ratified")
def test_every_contract_area_is_ratified() -> None:
    """The repository register must be ratified against repository evidence."""


scenarios("contract_ratification.feature")


@dataclasses.dataclass(slots=True)
class ScenarioState:
    """The register, evidence, and report shared by one scenario's steps."""

    register: model.Register | None = None
    evidence: model.EvidenceIndex | None = None
    report: model.RatificationReport | None = None


@pytest.fixture
def contract_scenario() -> ScenarioState:
    """Return fresh state for one scenario.

    Returns
    -------
    ScenarioState
        Empty state, so a step that runs out of order fails an assertion.
    """
    return ScenarioState()


@given("the repository ratification register")
def repository_register(contract_scenario: ScenarioState) -> None:
    """Load the seeded repository register."""
    contract_scenario.register = toml_register.load_register_file(
        REPOSITORY_ROOT / REGISTER_RELATIVE, REGISTER_RELATIVE
    )


@when("the register is audited against the repository evidence")
def audit_repository(contract_scenario: ScenarioState) -> None:
    """Collect repository evidence and audit the selected register."""
    register = contract_scenario.register
    assert register is not None, "the scenario must select a register first"
    runner = probe_runner.CorpusProbeRunner(
        process_runner.ProcessRunner(corpus_root=REPOSITORY_ROOT)
    )
    evidence = repository_evidence.collect_evidence_with_probes(
        REPOSITORY_ROOT, register, runner
    )
    contract_scenario.evidence = evidence
    contract_scenario.report = policy.audit_register(register, evidence)


@then(parsers.parse('the verdict is "{verdict}"'))
def verdict_is(contract_scenario: ScenarioState, verdict: str) -> None:
    """Assert the audited register's verdict."""
    report = contract_scenario.report
    assert report is not None, "the scenario must audit a register first"
    why = (
        f"expected verdict {verdict!r}, got {report.verdict.value!r}; "
        f"findings: {report.findings}"
    )
    assert report.verdict.value == verdict, why


@then("every contract area has an accepted owner verdict")
def every_area_is_accepted(contract_scenario: ScenarioState) -> None:
    """Assert every ratified area carries an accepted owner verdict."""
    register = contract_scenario.register
    assert register is not None, "the scenario must select a register first"
    accepted = {model.OwnerVerdict.ACCEPTED, model.OwnerVerdict.SUPERSEDED}
    unaccepted = [
        verdict.area.value
        for verdict in register.verdicts
        if verdict.area in model.RATIFIED_AREAS
        and verdict.owner_verdict not in accepted
    ]
    covered = {verdict.area for verdict in register.verdicts}
    missing = [area.value for area in model.RATIFIED_AREAS if area not in covered]
    assert not unaccepted, f"unaccepted owner verdicts: {unaccepted}"
    assert not missing, f"areas without a verdict: {missing}"


@given("a register that audits as ratified")
def ratified_fixture(
    contract_scenario: ScenarioState, ratified_register_text: str
) -> None:
    """Load the fixture register and assert its clean audit."""
    register = fixture_register(ratified_register_text)
    evidence = stub_evidence(register)
    report = policy.audit_register(register, evidence)
    why = f"the fixture must audit as ratified: {report.findings}"
    assert report.verdict is model.RatificationVerdict.RATIFIED, why
    assert not report.findings, why
    contract_scenario.register = register
    contract_scenario.evidence = evidence


@given(parsers.parse('the "{area}" area verdict is "{verdict}"'))
def set_area_verdict(contract_scenario: ScenarioState, area: str, verdict: str) -> None:
    """Replace one area's owner verdict."""
    register = contract_scenario.register
    assert register is not None, "the scenario must select a register first"
    member = model.ContractArea(area)
    assert any(item.area is member for item in register.verdicts), area
    verdicts = tuple(
        dataclasses.replace(item, owner_verdict=model.OwnerVerdict(verdict))
        if item.area is member
        else item
        for item in register.verdicts
    )
    contract_scenario.register = dataclasses.replace(register, verdicts=verdicts)


@given(parsers.parse('decision "{decision_id}" cites no counterexamples'))
def clear_decision_counterexamples(
    contract_scenario: ScenarioState, decision_id: str
) -> None:
    """Remove every counterexample a decision cites."""
    register = contract_scenario.register
    assert register is not None, "the scenario must select a register first"
    assert any(item.id == decision_id for item in register.decisions), decision_id
    decisions = tuple(
        dataclasses.replace(item, counterexamples=())
        if item.id == decision_id
        else item
        for item in register.decisions
    )
    contract_scenario.register = dataclasses.replace(register, decisions=decisions)


@given(parsers.parse('counterexample "{counterexample_id}" has effect "{effect}"'))
def set_counterexample_effect(
    contract_scenario: ScenarioState, counterexample_id: str, effect: str
) -> None:
    """Change one counterexample's effect."""
    register = contract_scenario.register
    assert register is not None, "the scenario must select a register first"
    known = any(item.id == counterexample_id for item in register.counterexamples)
    assert known, counterexample_id
    counterexamples = tuple(
        dataclasses.replace(item, effect=model.Effect(effect))
        if item.id == counterexample_id
        else item
        for item in register.counterexamples
    )
    contract_scenario.register = dataclasses.replace(
        register, counterexamples=counterexamples
    )


@given(parsers.parse('probe "{control_id}" expects the same output as "{witness_id}"'))
def match_control_to_witness(
    contract_scenario: ScenarioState, control_id: str, witness_id: str
) -> None:
    """Make one control probe expect its witness's outcome."""
    register = contract_scenario.register
    assert register is not None, "the scenario must select a register first"
    probes = {probe.id: probe for probe in register.probes}
    assert witness_id in probes, witness_id
    assert control_id in probes, control_id
    witness = probes[witness_id]
    control = probes[control_id]
    replacement = dataclasses.replace(
        control,
        expected_stdout=witness.expected_stdout,
        expected_stdout_prefix=witness.expected_stdout_prefix,
        expected_stderr=witness.expected_stderr,
        expected_stderr_prefix=witness.expected_stderr_prefix,
        expected_stdout_count_below=witness.expected_stdout_count_below,
        expected_status=witness.expected_status,
    )
    updated = tuple(
        replacement if probe.id == control_id else probe for probe in register.probes
    )
    contract_scenario.register = dataclasses.replace(register, probes=updated)
    evidence = contract_scenario.evidence
    assert evidence is not None, "the scenario must supply evidence first"
    outcomes = dict(evidence.probe_outcomes)
    outcomes[control_id] = model.ProbeOutcome(
        stdout=witness.expected_stdout,
        stderr=witness.expected_stderr or "",
        exit_status=witness.expected_status,
    )
    contract_scenario.evidence = dataclasses.replace(evidence, probe_outcomes=outcomes)


@when("the register is audited")
def audit_fixture(contract_scenario: ScenarioState) -> None:
    """Audit the mutated fixture register against its stub evidence."""
    register = contract_scenario.register
    evidence = contract_scenario.evidence
    assert register is not None, "the scenario must select a register first"
    assert evidence is not None, "the scenario must supply evidence first"
    contract_scenario.report = policy.audit_register(register, evidence)


@then(parsers.parse('exactly one finding names "{subject}"'))
def exactly_one_finding_names(contract_scenario: ScenarioState, subject: str) -> None:
    """Assert exactly one finding carries the named subject."""
    report = contract_scenario.report
    assert report is not None, "the scenario must audit a register first"
    named = [item for item in report.findings if item.subject == subject]
    why = f"expected one finding naming {subject!r}, got {report.findings}"
    assert len(named) == 1, why


def test_every_area_is_accepted_passes_for_an_accepted_register(
    ratified_register_text: str,
) -> None:
    """The ratification step passes when every area has an accepted verdict."""
    state = ScenarioState(register=fixture_register(ratified_register_text))
    every_area_is_accepted(state)
