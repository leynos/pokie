"""Compose pure corpus policy and explicit case verification.

The audit accepts loaded values; orchestration owns file reads and child
processes through the ProgramRunner port.
"""

import typing as typ

from job_corpus import comparison, findings, model, policy

if typ.TYPE_CHECKING:
    import collections.abc as cabc

    from job_corpus.ports import ProgramRunner


def audit_corpus(
    jobs: cabc.Sequence[model.CorpusJob],
    register: cabc.Sequence[model.RegisterEntry],
    task_ids: cabc.Sequence[str],
    findings_text: str,
) -> findings.AuditReport:
    """Audit loaded evidence in stable kind/subject/message order.

    Parameters
    ----------
    jobs : cabc.Sequence[model.CorpusJob]
        Loaded corpus jobs to validate.
    register : cabc.Sequence[model.RegisterEntry]
        Loaded decision-register rows.
    task_ids : cabc.Sequence[str]
        Roadmap task identifiers in delivery order.
    findings_text : str
        Findings document text that must mention observation identifiers.

    Returns
    -------
    findings.AuditReport
        Ordered findings and the separate contract verdict.
    """
    errors = (
        *policy.find_coverage_gaps(jobs),
        *policy.find_identity_errors(jobs),
        *policy.find_failure_mismatches(jobs),
        *policy.find_register_gaps(register, task_ids),
        *policy.find_evidence_mismatches(jobs, register),
        *policy.find_undocumented_observations(jobs, findings_text),
    )
    ordered = tuple(
        sorted(errors, key=lambda error: (error.kind, error.subject, error.message))
    )
    return findings.AuditReport(ordered, policy.derive_verdict(jobs))


def verify_case(
    job: model.CorpusJob,
    implementation: model.ScriptImplementation,
    case: model.JobCase,
    runner: ProgramRunner,
) -> findings.CaseResult:
    """Run one case and preserve both its observation and comparison findings.

    Parameters
    ----------
    job : model.CorpusJob
        The containing job, used for corpus-relative diagnostics.
    implementation : model.ScriptImplementation
        The executable implementation and its divergence declarations.
    case : model.JobCase
        The input case and specified outcome.
    runner : ProgramRunner
        The existing port that observes one implementation run.

    Returns
    -------
    findings.CaseResult
        The observation, classification, and diagnostic findings.
    """
    observed = runner.run(implementation, case)
    agreement = comparison.evaluate_agreement(implementation, case, observed)
    errors = []
    if agreement in {
        findings.Agreement.UNEXPECTED_DIFFERENCE,
        findings.Agreement.STALE_DIVERGENCE,
    }:
        declaration = comparison.declared_divergence(implementation, case)
        if (
            agreement is findings.Agreement.UNEXPECTED_DIFFERENCE
            and declaration is not None
        ):
            expected = (
                f"declared alternative {declaration.stdout!r} and status "
                f"{declaration.exit_status}"
            )
        else:
            expected = (
                f"expected {case.expected.stdout!r} and status "
                f"{case.expected.exit_status}"
            )
        errors.append(
            findings.Finding(
                findings.FindingKind.OUTCOME,
                f"{job.job_id}/{case.case_id}",
                f"{implementation.path}: {agreement}; "
                f"{expected}; observed {observed.stdout!r} "
                f"and status {observed.exit_status}; timed out {observed.timed_out}",
            )
        )
    if implementation.kind is model.ScriptKind.REFERENCE:
        errors.extend(_reference_diagnostics(job, case, observed))
    return findings.CaseResult(
        job.job_id, case.case_id, agreement, observed, tuple(errors)
    )


def _reference_diagnostics(
    job: model.CorpusJob, case: model.JobCase, observed: model.ObservedOutcome
) -> tuple[findings.Finding, ...]:
    """Check reference stderr; for example, a success must emit no diagnostic.

    Returns
    -------
    tuple[findings.Finding, ...]
    """
    if case.expected.failure is model.Failure.NONE:
        valid = observed.stderr == b""
    else:
        valid = observed.stderr.startswith(f"{case.expected.failure} error:".encode())
    if valid:
        return ()
    return (
        findings.Finding(
            findings.FindingKind.OUTCOME,
            f"{job.job_id}/{case.case_id}",
            f"invalid reference diagnostic {observed.stderr!r}",
        ),
    )
