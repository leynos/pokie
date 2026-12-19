"""Behavioural scenarios for the job corpus and decision register.

These scenarios state in prose what the parameterized tests state in data, and
they are the only tests that fail with a sentence rather than a parameter
identifier. Each step delegates to the same loaded corpus, register, and runner
used by the unit tests, so a scenario cannot agree with a promise the unit tests
contradict.
"""

import dataclasses
import pathlib

import pytest
from conftest import RepositoryEvidence  # ruff: ignore[typing-only-third-party-import] - pytest-bdd resolves a step's annotations when it finds the step function.
from job_corpus import audit, comparison, findings, model, ports, report
from job_corpus.adapters import (
    process_runner,
    toml_jobs,
)
from pytest_bdd import given, parsers, scenarios, then, when
from steps.job_corpus_execution import (
    audit_report_of,
    outcome_for,
    require_temp_root,
    run_cases,
)
from steps.job_corpus_policy import skip_without_awk
from steps.job_corpus_support import (
    MALFORMED_JOB,
    OBSERVATION_ID,
    ScenarioState,
    implementation_of,
    reference_of,
    replace_alternative,
    replace_case,
    replace_job,
    select_job,
)

scenarios("job_corpus.feature")


@pytest.fixture
def corpus_scenario() -> ScenarioState:
    """Return the empty state for one scenario.

    Returns
    -------
    ScenarioState
        Fresh state, so a step that runs before its ``Given`` fails on an
        assertion rather than on another scenario's leftovers.
    """
    return ScenarioState()


@given(parsers.parse('the repository job "{job_id}"'))
def repository_job(
    corpus_scenario: ScenarioState,
    repository_jobs: tuple[model.CorpusJob, ...],
    job_id: str,
) -> None:
    """Select one job from the committed corpus."""
    corpus_scenario.job = select_job(repository_jobs, job_id)


@given("the repository job corpus")
def repository_corpus(
    corpus_scenario: ScenarioState,
    repository_jobs: tuple[model.CorpusJob, ...],
) -> None:
    """Select the whole committed corpus."""
    corpus_scenario.jobs = repository_jobs


@given("the decision register in docs/decision-register.md")
def repository_register_step(
    corpus_scenario: ScenarioState,
    repository_register: tuple[model.RegisterEntry, ...],
) -> None:
    """Select the committed decision register."""
    corpus_scenario.register = repository_register


@given(parsers.parse('a temporary copy of the job "{job_id}"'))
def temporary_job(
    corpus_scenario: ScenarioState,
    repository_jobs: tuple[model.CorpusJob, ...],
    job_id: str,
) -> None:
    """Copy one job so a scenario can mutate it without touching the corpus."""
    repository_job(corpus_scenario, repository_jobs, job_id)
    corpus_scenario.jobs = repository_jobs


@given(parsers.parse('the job records an observation of kind "{kind}"'))
def add_observation(
    corpus_scenario: ScenarioState,
    repository_jobs: tuple[model.CorpusJob, ...],
    kind: str,
) -> None:
    """Append a temporary observation of the scenario's kind to the job."""
    job = corpus_scenario.job
    assert job is not None, "the scenario must copy a job first"
    observation = model.Observation(
        OBSERVATION_ID,
        model.ObservationKind(kind),
        ("DES-4.1",),
        (),
        "temporary scenario observation",
    )
    corpus_scenario.job = dataclasses.replace(
        job, observations=(*job.observations, observation)
    )
    corpus_scenario.jobs = replace_job(repository_jobs, corpus_scenario.job)


@given(
    parsers.parse('its "{case_id}" case expects standard output "{text}" and a newline')
)
def change_expected_output(
    corpus_scenario: ScenarioState, case_id: str, text: str
) -> None:
    """Replace one case's expected stdout with ``text`` plus a newline."""
    job = corpus_scenario.job
    assert job is not None, "the scenario must copy a job first"
    cases = {case.case_id: case for case in job.cases}
    assert case_id in cases, f"{job.job_id} holds no case {case_id!r}"
    case = dataclasses.replace(
        cases[case_id],
        expected=dataclasses.replace(
            cases[case_id].expected, stdout=f"{text}\n".encode()
        ),
    )
    corpus_scenario.job = replace_case(job, case)


@given(parsers.parse('its awk alternative declares a divergence on "{case_id}"'))
def add_divergence(corpus_scenario: ScenarioState, case_id: str) -> None:
    """Declare a temporary divergence on the job's awk alternative."""
    job = corpus_scenario.job
    assert job is not None, "the scenario must copy a job first"
    awk = implementation_of(job, model.ScriptKind.AWK)
    replacement = dataclasses.replace(
        awk,
        divergences=(
            *awk.divergences,
            model.Divergence(case_id, "temporary control", b"1 3\n", 0),
        ),
    )
    corpus_scenario.job = replace_alternative(job, replacement)


@given("its reference implementation never terminates")
def non_terminating_reference(
    corpus_scenario: ScenarioState, tmp_path: pathlib.Path
) -> None:
    """Point the copied job's reference at a script that sleeps past its limit."""
    job = corpus_scenario.job
    assert job is not None, "the scenario must copy a job first"
    script = tmp_path / "never.py"
    script.write_text("import time\ntime.sleep(30)\n", encoding="utf-8")
    reference = implementation_of(job, model.ScriptKind.REFERENCE)
    replacement = dataclasses.replace(
        reference, path=pathlib.PurePosixPath(script.name)
    )
    corpus_scenario.job = replace_alternative(job, replacement)
    corpus_scenario.temp_root = tmp_path


@given(parsers.parse('a decision register without the row for "{question}"'))
def register_without_row(
    corpus_scenario: ScenarioState,
    repository_register: tuple[model.RegisterEntry, ...],
    question: str,
) -> None:
    """Remove one question row from the temporary register."""
    corpus_scenario.register = tuple(
        row for row in repository_register if row.question.value != question
    )


@given(parsers.parse('a decision register whose "{question}" gates include "{task}"'))
def register_with_unknown_gate(
    corpus_scenario: ScenarioState,
    repository_register: tuple[model.RegisterEntry, ...],
    question: str,
    task: str,
) -> None:
    """Add an unknown roadmap task to one row's gates."""
    corpus_scenario.register = tuple(
        dataclasses.replace(row, gates=(*row.gates, task))
        if row.question.value == question
        else row
        for row in repository_register
    )


@given(parsers.parse('a temporary job file that lacks the key "{key}"'))
def malformed_job_file(
    corpus_scenario: ScenarioState, tmp_path: pathlib.Path, key: str
) -> None:
    """Write a job document whose case omits the named key."""
    assert key == "expected", f"this scenario only omits 'expected', got {key!r}"
    document = tmp_path / "jobs" / "broken-job" / "job.toml"
    document.parent.mkdir(parents=True)
    document.write_text(MALFORMED_JOB, encoding="utf-8")
    corpus_scenario.temp_root = tmp_path


@when("the job's reference implementation runs against every case")
def run_reference(
    corpus_scenario: ScenarioState,
    process_runner_instance: process_runner.ProcessRunner,
) -> None:
    """Run the job's oracle over every case and record what it produced."""
    job = corpus_scenario.job
    assert job is not None, "the scenario must select a job first"
    reference = reference_of(job)
    corpus_scenario.outcomes = run_cases(process_runner_instance, reference, job)


@when("the job's awk alternative runs against every case")
def run_awk(
    corpus_scenario: ScenarioState,
    process_runner_instance: process_runner.ProcessRunner,
) -> None:
    """Run the job's awk alternative over every case."""
    job = corpus_scenario.job
    assert job is not None, "the scenario must select a job first"
    awk = implementation_of(job, model.ScriptKind.AWK)
    skip_without_awk(job, awk, process_runner_instance)
    corpus_scenario.implementation = awk
    corpus_scenario.outcomes = run_cases(process_runner_instance, awk, job)


@when(
    parsers.parse(
        "the job's reference implementation runs with a {seconds} second limit"
    )
)
def run_reference_with_limit(
    corpus_scenario: ScenarioState,
    process_runner_instance: process_runner.ProcessRunner,
    seconds: str,
) -> None:
    """Run the job's reference with an explicit timeout and corpus root."""
    job = corpus_scenario.job
    assert job is not None, "the scenario must copy a job first"
    runner = dataclasses.replace(
        process_runner_instance,
        corpus_root=require_temp_root(corpus_scenario),
        timeout=float(seconds),
    )
    corpus_scenario.outcomes = run_cases(runner, reference_of(job), job)


@when("the corpus is audited")
def audit_corpus_step(
    corpus_scenario: ScenarioState,
    repository_evidence: RepositoryEvidence,
) -> None:
    """Audit the selected corpus and register."""
    jobs = (
        corpus_scenario.jobs
        if corpus_scenario.jobs is not None
        else repository_evidence.jobs
    )
    register = (
        corpus_scenario.register
        if corpus_scenario.register is not None
        else repository_evidence.register
    )
    corpus_scenario.audit_report = audit.audit_corpus(
        jobs, register, repository_evidence.task_ids, repository_evidence.findings_text
    )


@when("the corpus is loaded")
def load_corpus_step(corpus_scenario: ScenarioState) -> None:
    """Load the temporary corpus, recording an evidence format error."""
    try:
        toml_jobs.load_jobs(require_temp_root(corpus_scenario))
    except ports.EvidenceFormatError as error:
        corpus_scenario.load_error = error


@then("every observed outcome matches its expected outcome")
def every_outcome_matches(corpus_scenario: ScenarioState) -> None:
    """Compare every recorded run with the outcome the corpus specifies."""
    assert corpus_scenario.outcomes, "the scenario must run the reference first"
    mismatched = [
        f"{case.case_id}: expected {case.expected.stdout!r}, "
        f"observed {outcome.stdout!r}"
        for case, outcome in corpus_scenario.outcomes
        if outcome.stdout != case.expected.stdout
        or outcome.exit_status != case.expected.exit_status
    ]
    assert not mismatched, "; ".join(mismatched)


@then("the audit reports no findings")
def audit_has_no_findings(corpus_scenario: ScenarioState) -> None:
    """Assert that the audit found nothing actionable."""
    report_value = audit_report_of(corpus_scenario)
    assert not report_value.findings, report.render_report(report_value)


@then(parsers.parse('the verdict is "{verdict}"'))
def verdict_is(corpus_scenario: ScenarioState, verdict: str) -> None:
    """Assert the audit's contract verdict."""
    report_value = audit_report_of(corpus_scenario)
    assert report_value.verdict.value == verdict, report.render_report(report_value)


@then(
    parsers.parse(
        'the case "{case_id}" reports expected "{expected}" and observed "{observed}"'
    )
)
def case_reports_expected_and_observed(
    corpus_scenario: ScenarioState,
    case_id: str,
    expected: str,
    observed: str,
) -> None:
    """Assert the mismatch names both the expected and observed outputs."""
    case, outcome = outcome_for(corpus_scenario, case_id)
    why = (
        f"{case.case_id}: expected {case.expected.stdout!r} and observed "
        f"{outcome.stdout!r}"
    )
    assert case.expected.stdout == f"{expected}\n".encode(), why
    assert outcome.stdout == f"{observed}\n".encode(), why


@then(parsers.parse('the case "{case_id}" reports a stale divergence'))
def case_reports_stale_divergence(corpus_scenario: ScenarioState, case_id: str) -> None:
    """Assert that a declared divergence now agrees with the oracle."""
    implementation = corpus_scenario.implementation
    assert implementation is not None, "the scenario must run an alternative first"
    case, outcome = outcome_for(corpus_scenario, case_id)
    agreement = comparison.evaluate_agreement(implementation, case, outcome)
    assert agreement is findings.Agreement.STALE_DIVERGENCE, agreement


@then(parsers.parse('the case "{case_id}" reports a timeout'))
def case_reports_timeout(corpus_scenario: ScenarioState, case_id: str) -> None:
    """Assert that a run exceeded its time limit."""
    _, outcome = outcome_for(corpus_scenario, case_id)
    assert outcome.timed_out, f"{case_id} did not time out: {outcome!r}"


@then(parsers.parse('the audit reports that "{question}" has no owner'))
def audit_reports_missing_owner(corpus_scenario: ScenarioState, question: str) -> None:
    """Assert the audit reports a missing register row for the question."""
    report_value = audit_report_of(corpus_scenario)
    matches = [
        finding
        for finding in report_value.findings
        if finding.subject == question
        and finding.kind is findings.FindingKind.REGISTER
        and finding.message == "has no owner"
    ]
    assert matches, report.render_report(report_value)


@then(parsers.parse('the audit reports that "{task}" is not a roadmap task'))
def audit_reports_unknown_task(corpus_scenario: ScenarioState, task: str) -> None:
    """Assert the audit flags an unknown roadmap task."""
    report_value = audit_report_of(corpus_scenario)
    matches = [
        finding
        for finding in report_value.findings
        if finding.message == f"unknown task {task}"
    ]
    assert matches, report.render_report(report_value)


@then(parsers.parse('loading fails naming the job file and the key "{key}"'))
def loading_fails_naming_file_and_key(corpus_scenario: ScenarioState, key: str) -> None:
    """Assert the loader locates the malformed job file and missing key."""
    error = corpus_scenario.load_error
    assert error is not None, "the malformed job file loaded without error"
    assert error.path.name == "job.toml", error
    assert "broken-job" in error.path.parts, error
    assert error.key.endswith(key), error
