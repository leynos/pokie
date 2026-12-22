"""Record-normalization controls for CRLF input across implementations.

The reference oracles strip trailing carriage returns and linefeeds from each
record. Alternatives must follow that normalization, including shell
alternatives that filter bytes with `grep`, without stripping carriage returns
inside a record.
"""

import dataclasses
import pathlib

import pytest
from job_corpus import comparison, model
from job_corpus.adapters import process_runner, toml_jobs
from steps.job_corpus_policy import clear_ci, skip_without_awk
from steps.job_corpus_support import (
    implementation_of,
    select_job,
)

CORPUS_ROOT = pathlib.Path(__file__).resolve().parent / "job_corpus"
"""The committed corpus whose CRLF controls are parameterized below."""

JOBS = toml_jobs.load_jobs(CORPUS_ROOT)
"""The committed jobs, loaded once for the parameterized controls."""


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


def _run_crlf_control(
    runner: process_runner.ProcessRunner,
    job: model.CorpusJob,
    case: model.JobCase,
    implementation: model.ScriptImplementation,
) -> None:
    """Run one CRLF-converted control and assert it matches the expected outcome.

    Parameters
    ----------
    runner : process_runner.ProcessRunner
        The runner that executes the implementation.
    job : model.CorpusJob
        The job that owns the case and implementation.
    case : model.JobCase
        The case whose inputs are converted to CRLF.
    implementation : model.ScriptImplementation
        The implementation under test.
    """
    skip_without_awk(job, implementation, runner)
    converted = _as_crlf(case)
    outcome = runner.run(implementation, converted)
    agrees = comparison.compare_outcome(
        converted.expected, outcome, implementation.comparison
    )
    why = (
        f"{job.job_id}/{case.case_id}/{implementation.path} on "
        f"CRLF input: expected {converted.expected.stdout!r} with "
        f"status {converted.expected.exit_status} under "
        f"{implementation.comparison}; observed {outcome.stdout!r}, status "
        f"{outcome.exit_status}, stderr {outcome.stderr!r}"
    )
    assert agrees, why
    assert outcome.stderr == b"", why


_CRLF_CASES = [
    pytest.param(
        job,
        case,
        implementation,
        id=f"{job.job_id}/{case.case_id}/{implementation.path.name}",
    )
    for job, case, implementation in _crlf_controls(JOBS)
]
"""One parameter per CRLF control, so awk-dependent ones skip independently."""


def test_crlf_sweep_has_controls(
    repository_jobs: tuple[model.CorpusJob, ...],
) -> None:
    """The committed corpus must exercise at least one CRLF control."""
    assert _crlf_controls(repository_jobs), (
        "the corpus must exercise at least one CRLF control"
    )


@pytest.mark.parametrize(("job", "case", "implementation"), _CRLF_CASES)
def test_crlf_inputs_normalize_for_every_implementation(
    job: model.CorpusJob,
    case: model.JobCase,
    implementation: model.ScriptImplementation,
    process_runner_instance: process_runner.ProcessRunner,
) -> None:
    """Every implementation reproduces its expected outcome on CRLF input."""
    _run_crlf_control(process_runner_instance, job, case, implementation)


def test_non_awk_crlf_control_runs_without_awk(
    monkeypatch: pytest.MonkeyPatch,
    repository_jobs: tuple[model.CorpusJob, ...],
    corpus_root: pathlib.Path,
) -> None:
    """A CRLF control that needs no awk runs when awk is unavailable outside CI."""
    clear_ci(monkeypatch)
    job = select_job(repository_jobs, "filter-error-lines")
    implementation = implementation_of(job, model.ScriptKind.SHELL)
    runner = process_runner.ProcessRunner(corpus_root=corpus_root, awk_executable=None)
    case = next(case for case in job.cases if _is_crlf_checkable(case, implementation))
    _run_crlf_control(runner, job, case, implementation)


@pytest.mark.parametrize(
    ("stdout", "accepted"),
    [
        pytest.param(b"503 1\n200 3\n404 1\n", True, id="reordered-lines"),
        pytest.param(b"200 2\n404 1\n503 1\n", False, id="incorrect-counts"),
        pytest.param(b"503 1\n200 3\n404 1", False, id="missing-final-newline"),
    ],
)
def test_sorted_lines_crlf_control_uses_declared_comparison(
    monkeypatch: pytest.MonkeyPatch,
    stdout: bytes,
    accepted: bool,  # ruff: ignore[boolean-annotated-positional-parameter] - pytest supplies parametrized values positionally
    process_runner_instance: process_runner.ProcessRunner,
) -> None:
    """The CRLF control honours sorted-lines and rejects other differences."""
    job = select_job(JOBS, "aggregate-status-counts")
    implementation = implementation_of(job, model.ScriptKind.AWK)
    case = next(
        case
        for case in job.cases
        if case.case_id == "access-log" and _is_crlf_checkable(case, implementation)
    )
    observed = model.ObservedOutcome(stdout, b"", 0)
    monkeypatch.setattr(
        process_runner.ProcessRunner,
        "run",
        lambda _self, _implementation, _case: observed,
    )
    if accepted:
        _run_crlf_control(process_runner_instance, job, case, implementation)
        return
    with pytest.raises(AssertionError, match="CRLF input"):
        _run_crlf_control(process_runner_instance, job, case, implementation)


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
    """Interior returns and NUL bytes survive; trailing returns are stripped."""
    job = select_job(repository_jobs, "filter-error-lines")
    implementation = implementation_of(job, kind)
    skip_without_awk(job, implementation, process_runner_instance)
    expected = b"ERROR inside\rline\nERROR\x00x\nERROR two\n"
    case = model.JobCase(
        case_id="interior-trailing-and-nul-bytes",
        tags=(),
        operands=("a.log", "b.log"),
        inputs=(
            model.InputFile("a.log", b"ERROR inside\rline\nERROR\x00x\r\r\n"),
            model.InputFile("b.log", b"INFO\r\nERROR two\r\n"),
        ),
        expected=model.ExpectedOutcome(expected, 0, model.Failure.NONE),
        earliest_task="1.1.1",
    )
    outcome = process_runner_instance.run(implementation, case)
    why = (
        f"{kind}: expected {expected!r} with interior CR and NUL preserved and "
        f"trailing CRs stripped; observed {outcome.stdout!r}, status "
        f"{outcome.exit_status}, stderr {outcome.stderr!r}"
    )
    assert outcome.stdout == expected, why
    assert outcome.exit_status == 0, why
    assert outcome.stderr == b"", why
