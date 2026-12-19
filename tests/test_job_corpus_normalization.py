"""Record-normalization controls for CRLF input across implementations.

The reference oracles strip trailing carriage returns and linefeeds from each
record. Alternatives must follow that normalization, including shell
alternatives that filter bytes with `grep`, without stripping carriage returns
inside a record.
"""

import dataclasses
import typing as typ

import pytest
from job_corpus import model
from steps.job_corpus_support import implementation_of, select_job, skip_without_awk

if typ.TYPE_CHECKING:
    from job_corpus.adapters import process_runner


def _as_crlf(case: model.JobCase) -> model.JobCase:
    """Return a copy of ``case`` whose inputs all use CRLF line endings.

    Parameters
    ----------
    case : model.JobCase
        The case whose inputs to convert.

    Returns
    -------
    model.JobCase
        The converted case with a distinct identifier.
    """
    inputs = tuple(
        dataclasses.replace(
            input_file,
            content=input_file.content.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"),
        )
        for input_file in case.inputs
    )
    return dataclasses.replace(case, case_id=f"{case.case_id}-crlf", inputs=inputs)


def _is_crlf_checkable(
    case: model.JobCase, implementation: model.ScriptImplementation
) -> bool:
    """Return whether a case and implementation should be checked on CRLF.

    Returns
    -------
    bool
    """
    if case.expected.failure is not model.Failure.NONE:
        return False
    return not any(
        divergence.case_id == case.case_id for divergence in implementation.divergences
    )


def _crlf_controls(
    jobs: tuple[model.CorpusJob, ...],
) -> list[tuple[model.CorpusJob, model.JobCase, model.ScriptImplementation]]:
    """Return job, case, and script triples covered by CRLF parity checks.

    Returns
    -------
    list[tuple[model.CorpusJob, model.JobCase, model.ScriptImplementation]]
        The checkable triples in corpus order.
    """
    return [
        (job, case, implementation)
        for job in jobs
        for implementation in job.alternatives
        if isinstance(implementation, model.ScriptImplementation)
        for case in job.cases
        if _is_crlf_checkable(case, implementation)
    ]


def test_crlf_inputs_normalize_for_every_implementation(
    repository_jobs: tuple[model.CorpusJob, ...],
    process_runner_instance: process_runner.ProcessRunner,
) -> None:
    """Every implementation reproduces its expected outcome on CRLF input."""
    controls = _crlf_controls(repository_jobs)
    assert controls, "the corpus must exercise at least one CRLF control"
    for job, case, implementation in controls:
        skip_without_awk(job, implementation, process_runner_instance)
        converted = _as_crlf(case)
        outcome = process_runner_instance.run(implementation, converted)
        why = (
            f"{job.job_id}/{case.case_id}/{implementation.path} on "
            f"CRLF input: expected {converted.expected.stdout!r} with "
            f"status 0; observed {outcome.stdout!r}, status "
            f"{outcome.exit_status}, stderr {outcome.stderr!r}"
        )
        assert outcome.stdout == converted.expected.stdout, why
        assert outcome.exit_status == 0, why
        assert outcome.stderr == b"", why


@pytest.mark.parametrize(
    "kind",
    [model.ScriptKind.REFERENCE, model.ScriptKind.AWK, model.ScriptKind.SHELL],
    ids=["reference", "awk", "shell"],
)
def test_filter_error_lines_strips_only_trailing_returns(
    kind: model.ScriptKind,
    repository_jobs: tuple[model.CorpusJob, ...],
    process_runner_instance: process_runner.ProcessRunner,
) -> None:
    """Interior carriage returns survive; trailing ones are stripped."""
    job = select_job(repository_jobs, "filter-error-lines")
    implementation = implementation_of(job, kind)
    skip_without_awk(job, implementation, process_runner_instance)
    expected = b"ERROR inside\rline\nERROR\nERROR two\n"
    case = model.JobCase(
        case_id="interior-and-trailing-returns",
        tags=(),
        operands=("a.log", "b.log"),
        inputs=(
            model.InputFile("a.log", b"ERROR inside\rline\nERROR\r\r\n"),
            model.InputFile("b.log", b"INFO\r\nERROR two\r\n"),
        ),
        expected=model.ExpectedOutcome(expected, 0, model.Failure.NONE),
        earliest_task="1.1.1",
    )
    outcome = process_runner_instance.run(implementation, case)
    why = (
        f"{kind}: expected {expected!r} with interior CR preserved and trailing "
        f"CRs stripped; observed {outcome.stdout!r}, status "
        f"{outcome.exit_status}, stderr {outcome.stderr!r}"
    )
    assert outcome.stdout == expected, why
    assert outcome.exit_status == 0, why
    assert outcome.stderr == b"", why
