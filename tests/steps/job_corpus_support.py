"""Shared state and value builders for the job corpus scenarios.

Keeping these helpers out of the step module holds each scenario module below
the repository's code-file size limit while the steps still delegate to one
set of corpus selection and mutation functions.
"""

import dataclasses
import typing as typ

from job_corpus import findings, model, ports

if typ.TYPE_CHECKING:
    import pathlib

OBSERVATION_ID = "OBS-99"
"""A temporary observation identifier that cannot collide with the corpus."""

MALFORMED_JOB = """\
schema = 1
id = "broken-job"
title = "Malformed temporary job"
category = "filtering"
goals = ["G1"]
decisions = ["Q1"]
contracts = ["DES-4.1"]
evidence_status = "Assumption"
provenance = ["synthetic"]
program = { path = "program.pokie", args = [] }

[[alternatives]]
kind = "reference"
path = "reference.py"

[[cases]]
id = "case"
tags = []
operands = ["input.log"]
inputs = [{ name = "input.log", text = "x\\n" }]
earliest_task = "2.1.3"
"""
"""A minimal job document whose first case omits the required ``expected`` key."""


@dataclasses.dataclass(slots=True)
class ScenarioState:
    """The state the steps of one scenario share.

    pytest-bdd has no implicit context object, so each scenario gets one of
    these through a fixture rather than through a module-level global that
    would leak between scenarios.
    """

    job: model.CorpusJob | None = None
    jobs: tuple[model.CorpusJob, ...] | None = None
    register: tuple[model.RegisterEntry, ...] | None = None
    outcomes: tuple[tuple[model.JobCase, model.ObservedOutcome], ...] = ()
    implementation: model.ScriptImplementation | None = None
    audit_report: findings.AuditReport | None = None
    load_error: ports.EvidenceFormatError | None = None
    temp_root: pathlib.Path | None = None


def select_job(jobs: tuple[model.CorpusJob, ...], job_id: str) -> model.CorpusJob:
    """Return the loaded job with the given identifier.

    Parameters
    ----------
    jobs : tuple[model.CorpusJob, ...]
        Every job the repository holds.
    job_id : str
        The identifier a scenario named.

    Returns
    -------
    model.CorpusJob
        The matching job. A tuple with no such identifier fails the assertion
        that names the jobs the corpus does hold, rather than picking one.
    """
    by_id = {job.job_id: job for job in jobs}
    why = f"the corpus holds no job {job_id!r}; it holds {sorted(by_id)!r}"
    assert job_id in by_id, why
    return by_id[job_id]


def reference_of(job: model.CorpusJob) -> model.ScriptImplementation:
    """Return the oracle implementation of a job.

    Parameters
    ----------
    job : model.CorpusJob
        The job whose oracle is wanted.

    Returns
    -------
    model.ScriptImplementation
        The job's reference implementation. A job that declares no reference
        fails the assertion that names it, which would otherwise leave the
        scenario with nothing to run.
    """
    return implementation_of(job, model.ScriptKind.REFERENCE)


def implementation_of(
    job: model.CorpusJob, kind: model.ScriptKind
) -> model.ScriptImplementation:
    """Return an executable implementation of the requested kind.

    Parameters
    ----------
    job : model.CorpusJob
        The job whose alternative is wanted.
    kind : model.ScriptKind
        The implementation kind a scenario named.

    Returns
    -------
    model.ScriptImplementation
        The named executable alternative.
    """
    found = [
        alternative
        for alternative in job.alternatives
        if isinstance(alternative, model.ScriptImplementation)
        and alternative.kind is kind
    ]
    assert found, f"{job.job_id} declares no {kind} implementation"
    return found[0]


def replace_job(
    jobs: tuple[model.CorpusJob, ...], replacement: model.CorpusJob
) -> tuple[model.CorpusJob, ...]:
    """Return jobs with the same identifier replaced by ``replacement``.

    Returns
    -------
    tuple[model.CorpusJob, ...]
        The updated tuple.
    """
    return tuple(
        replacement if job.job_id == replacement.job_id else job for job in jobs
    )


def replace_case(job: model.CorpusJob, replacement: model.JobCase) -> model.CorpusJob:
    """Return a job with one case replaced.

    Returns
    -------
    model.CorpusJob
        The updated job.
    """
    return dataclasses.replace(
        job,
        cases=tuple(
            replacement if case.case_id == replacement.case_id else case
            for case in job.cases
        ),
    )


def replace_alternative(
    job: model.CorpusJob, replacement: model.ScriptImplementation
) -> model.CorpusJob:
    """Return a job with one executable alternative replaced.

    Returns
    -------
    model.CorpusJob
        The updated job.
    """
    return dataclasses.replace(
        job,
        alternatives=tuple(
            replacement
            if isinstance(alternative, model.ScriptImplementation)
            and alternative.kind is replacement.kind
            else alternative
            for alternative in job.alternatives
        ),
    )


def run_cases(
    runner: ports.ProgramRunner,
    implementation: model.ScriptImplementation,
    job: model.CorpusJob,
) -> tuple[tuple[model.JobCase, model.ObservedOutcome], ...]:
    """Run one implementation over every case in the job.

    Returns
    -------
    tuple[tuple[model.JobCase, model.ObservedOutcome], ...]
        Each case paired with its observed outcome.
    """
    return tuple((case, runner.run(implementation, case)) for case in job.cases)


def require_temp_root(state: ScenarioState) -> pathlib.Path:
    """Return the scenario's temporary root, or fail naming the missing step.

    Returns
    -------
    pathlib.Path
        The temporary directory the scenario created.
    """
    root = state.temp_root
    assert root is not None, "the scenario needs a temp root"
    return root


def audit_report_of(state: ScenarioState) -> findings.AuditReport:
    """Return the scenario's audit report, or fail naming the missing step.

    Returns
    -------
    findings.AuditReport
        The audit result the scenario requested.
    """
    report = state.audit_report
    assert report is not None, "the scenario must audit the corpus first"
    return report


def outcome_for(
    state: ScenarioState, case_id: str
) -> tuple[model.JobCase, model.ObservedOutcome]:
    """Return the recorded case and outcome for an identifier.

    Returns
    -------
    tuple[model.JobCase, model.ObservedOutcome]
        The matching pair.
    """
    found = [
        (case, outcome) for case, outcome in state.outcomes if case.case_id == case_id
    ]
    assert found, f"the scenario recorded no outcome for {case_id!r}"
    return found[0]
