"""Case execution and recorded-result accessors for job corpus scenarios.

These helpers run an implementation over a job's cases and read the state a
pytest-bdd scenario recorded through its shared fixture.
"""

import typing as typ

if typ.TYPE_CHECKING:
    import pathlib

    from job_corpus import findings, model, ports

    from steps.job_corpus_support import ScenarioState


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
