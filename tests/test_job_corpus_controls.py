"""Synthetic controls for multi-file lifecycles, latency, and input failures.

These controls exercise inputs beyond the committed case inventory so a
regression in state across operands, zero samples, unmatched latency records,
or an input failure fails without changing the corpus's eighteen-case plan.
"""

import dataclasses
import itertools

import pytest
from job_corpus import model
from job_corpus.adapters import process_runner
from steps.job_corpus_support import (
    implementation_of,
    select_job,
    skip_without_awk,
)


@dataclasses.dataclass(frozen=True, slots=True)
class Control:
    """A synthetic case and the exact stdout it must produce."""

    job_id: str
    case: model.JobCase


def _case(
    case_id: str,
    inputs: tuple[tuple[str, bytes], ...],
    expected_stdout: bytes,
) -> model.JobCase:
    """Build a synthetic case whose operands are all its named inputs.

    Returns
    -------
    model.JobCase
        The case carrying the expected outcome.
    """
    return model.JobCase(
        case_id=case_id,
        tags=(),
        operands=tuple(name for name, _ in inputs),
        inputs=tuple(itertools.starmap(model.InputFile, inputs)),
        expected=model.ExpectedOutcome(expected_stdout, 0, model.Failure.NONE),
        earliest_task="1.1.1",
    )


CONTROLS = (
    pytest.param(
        Control(
            "filter-first-timeouts",
            _case(
                "cross-file-timeouts",
                (
                    ("a.log", b"ordinary\ntimeout one\n"),
                    ("b.log", b"timeout two\ntimeout three\n"),
                ),
                b"timeout one\ntimeout two\nread 3\n",
            ),
        ),
        id="first-timeouts-state-across-files",
    ),
    pytest.param(
        Control(
            "filter-first-timeouts",
            _case(
                "exit-skips-later-files",
                (
                    ("a.log", b"timeout one\ntimeout two\n"),
                    ("b.log", b"timeout three\n"),
                ),
                b"timeout one\ntimeout two\nread 2\n",
            ),
        ),
        id="first-timeouts-early-exit-skips-later-files",
    ),
    pytest.param(
        Control(
            "filter-skip-comments",
            _case(
                "cross-file-record-numbers",
                (
                    ("a.log", b"# comment\nERROR one\n"),
                    ("b.log", b"x y z\nERROR two\n"),
                ),
                b"error: ERROR one\nlong: 3\nerror: ERROR two\n",
            ),
        ),
        id="skip-comments-record-number-across-files",
    ),
    pytest.param(
        Control(
            "validate-last-good-uid",
            _case(
                "cross-file-binding",
                (
                    ("a.log", b"uid=42\nuid=-1\n"),
                    ("b.log", b"uid=7\nuid=x\n"),
                ),
                b"7 2\n",
            ),
        ),
        id="last-good-uid-state-across-files",
    ),
    pytest.param(
        Control(
            "aggregate-endpoint-latency",
            _case(
                "zero-samples",
                (("latency.log", b"/a 0\n/a 10\n"),),
                b"/a 5.00\nrejected 0 of 2\n",
            ),
        ),
        id="latency-zero-samples-counted",
    ),
    pytest.param(
        Control(
            "aggregate-endpoint-latency",
            _case(
                "unmatched-records",
                (("latency.log", b"unmatched\n/a 10\nthree fields here\n/a 20\n"),),
                b"/a 15.00\nrejected 0 of 4\n",
            ),
        ),
        id="latency-unmatched-records-skipped",
    ),
)


@pytest.mark.parametrize(
    "kind",
    [model.ScriptKind.REFERENCE, model.ScriptKind.AWK],
    ids=["reference", "awk"],
)
@pytest.mark.parametrize("control", CONTROLS)
def test_synthetic_control_matches_expected_outcome(
    control: Control,
    kind: model.ScriptKind,
    repository_jobs: tuple[model.CorpusJob, ...],
    process_runner_instance: process_runner.ProcessRunner,
) -> None:
    """Reference and awk implementations reproduce each synthetic control."""
    is_runner = isinstance(process_runner_instance, process_runner.ProcessRunner)
    why = "the fixture must provide the corpus process runner"
    assert is_runner, why
    job = select_job(repository_jobs, control.job_id)
    implementation = implementation_of(job, kind)
    skip_without_awk(job, implementation, process_runner_instance)
    outcome = process_runner_instance.run(implementation, control.case)
    why = (
        f"{control.job_id}/{control.case.case_id}/{kind}: expected "
        f"{control.case.expected.stdout!r} and status 0; observed "
        f"{outcome.stdout!r} and status {outcome.exit_status} ({outcome.stderr!r})"
    )
    assert outcome.stdout == control.case.expected.stdout, why
    assert outcome.exit_status == 0, why
    assert outcome.stderr == b"", why


def test_user_record_oracle_classifies_invalid_utf8_input(
    repository_jobs: tuple[model.CorpusJob, ...],
    process_runner_instance: process_runner.ProcessRunner,
) -> None:
    """Invalid UTF-8 is an input error, not an uncaught traceback."""
    job = select_job(repository_jobs, "validate-user-records")
    reference = implementation_of(job, model.ScriptKind.REFERENCE)
    case = model.JobCase(
        case_id="invalid-utf8-input",
        tags=(),
        operands=("users.log",),
        inputs=(model.InputFile("users.log", b"user=ada uid=42\n\xff\n"),),
        expected=model.ExpectedOutcome(b"", 1, model.Failure.INPUT),
        earliest_task="1.1.1",
    )
    outcome = process_runner_instance.run(reference, case)
    why = (
        f"expected status 1 and an input error prefix; observed "
        f"status {outcome.exit_status}, stdout {outcome.stdout!r}, "
        f"stderr {outcome.stderr!r}"
    )
    assert outcome.exit_status == 1, why
    assert outcome.stdout == b"", why
    assert outcome.stderr.startswith(b"input error:"), why
    assert b"Traceback" not in outcome.stderr, why
