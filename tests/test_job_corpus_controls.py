"""Synthetic controls for multi-file lifecycles, latency, and input failures.

These controls exercise inputs beyond the committed case inventory so a
regression in state across operands, zero samples, unmatched latency records,
a hidden shell pipeline failure, or an input failure fails without changing
the corpus's twenty-three-case plan.
"""

import dataclasses
import itertools
import subprocess  # ruff: ignore[suspicious-subprocess-import] - controls run oracle scripts directly, as the runner materializes inputs.
import sys
import typing as typ

import pytest
from job_corpus import model
from job_corpus.adapters import process_runner
from steps.job_corpus_policy import skip_without_awk
from steps.job_corpus_support import (
    implementation_of,
    select_job,
)

if typ.TYPE_CHECKING:
    import pathlib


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


def _assert_succeeded(
    outcome: model.ObservedOutcome,
    case: model.JobCase,
    why: str,
) -> None:
    """Assert a run produced the case's expected stdout and exited cleanly."""
    assert outcome.stdout == case.expected.stdout, why
    assert outcome.exit_status == 0, why
    assert outcome.stderr == b"", why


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
            "validate-last-good-uid",
            _case(
                "unset-binding",
                (("a.log", b"uid=-1\nuid=x\n"),),
                b"None 0\n",
            ),
        ),
        id="last-good-uid-unset-prints-none",
    ),
    pytest.param(
        Control(
            "validate-last-good-uid",
            _case(
                "accepted-zero",
                (("a.log", b"uid=0\nuid=-1\n"),),
                b"0 1\n",
            ),
        ),
        id="last-good-uid-accepted-zero-survives",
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
    pytest.param(
        Control(
            "filter-error-lines",
            _case(
                "bracketed-word-boundary",
                (
                    (
                        "events.log",
                        b"[ERROR] bracketed\nERROR_code joined\nERROR valid\n",
                    ),
                ),
                b"[ERROR] bracketed\nERROR valid\n",
            ),
        ),
        id="filter-error-lines-ascii-word-boundaries",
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


def test_shell_pipeline_propagates_partial_upstream_failure(
    tmp_path: pathlib.Path,
    repository_jobs: tuple[model.CorpusJob, ...],
    process_runner_instance: process_runner.ProcessRunner,
) -> None:
    """An awk that fails after matching partial output cannot be hidden."""
    job = select_job(repository_jobs, "aggregate-status-counts")
    shell = implementation_of(job, model.ScriptKind.SHELL)
    case = next(case for case in job.cases if case.case_id == "invalid-utf8")
    failing_awk = tmp_path / "partial-failure-awk"
    failing_awk.write_text("#!/bin/sh\nprintf '200\\n'\nexit 2\n", encoding="utf-8")
    failing_awk.chmod(0o755)
    runner = dataclasses.replace(
        process_runner_instance, awk_executable=str(failing_awk)
    )
    outcome = runner.run(shell, case)
    why = (
        "a pipeline stage that prints matching partial output before failing "
        f"must exit non-zero; observed status {outcome.exit_status}, "
        f"stdout {outcome.stdout!r}, stderr {outcome.stderr!r}"
    )
    assert outcome.exit_status == 2, why
    assert outcome.stdout == b"", why


def test_filter_error_lines_shell_omits_file_prefixes(
    repository_jobs: tuple[model.CorpusJob, ...],
    process_runner_instance: process_runner.ProcessRunner,
) -> None:
    """Filtering several files must print records without grep filename prefixes."""
    job = select_job(repository_jobs, "filter-error-lines")
    shell = implementation_of(job, model.ScriptKind.SHELL)
    case = _case(
        "multi-file",
        (
            ("a.log", b"INFO only\n"),
            ("b.log", b"ERROR one\n"),
            ("c.log", b"ERROR two\n"),
        ),
        b"ERROR one\nERROR two\n",
    )
    outcome = process_runner_instance.run(shell, case)
    why = (
        "each operand must be filtered separately so grep prints no file prefix; "
        f"observed stdout {outcome.stdout!r}, status {outcome.exit_status}, "
        f"stderr {outcome.stderr!r}"
    )
    _assert_succeeded(outcome, case, why)


def test_optional_unit_reference_falls_back_when_integer_conversion_rejects(
    repository_jobs: tuple[model.CorpusJob, ...],
    process_runner_instance: process_runner.ProcessRunner,
) -> None:
    """Oversized digit captures fall through to the unknown-unit case cleanly."""
    job = select_job(repository_jobs, "validate-optional-unit")
    reference = implementation_of(job, model.ScriptKind.REFERENCE)
    oversized = "9" * 4301
    case = _case(
        "oversized-digits",
        (("sizes.log", f"size={oversized}\nsize={oversized} unit=KiB\n".encode()),),
        b"unknown unit None\nunknown unit KiB\n",
    )
    outcome = process_runner_instance.run(reference, case)
    why = (
        "integer conversion limits must select the fallback case without a "
        f"traceback; observed stdout {outcome.stdout!r}, status "
        f"{outcome.exit_status}, stderr {outcome.stderr!r}"
    )
    _assert_succeeded(outcome, case, why)


def test_reference_oracles_classify_missing_operand_as_input_error(
    tmp_path: pathlib.Path,
    repository_jobs: tuple[model.CorpusJob, ...],
    corpus_root: pathlib.Path,
) -> None:
    """A missing operand is an input error, with no final aggregate printed."""
    present = tmp_path / "present.log"
    present.write_bytes(b"a,b,c\n")
    missing = tmp_path / "missing.log"
    for job in repository_jobs:
        reference = implementation_of(job, model.ScriptKind.REFERENCE)
        script = corpus_root / reference.path
        completed = subprocess.run(  # ruff: ignore[subprocess-without-shell-equals-true] - fixed argument list, no shell.
            [
                sys.executable,
                "-I",
                str(script),
                *reference.args,
                str(present),
                str(missing),
            ],
            capture_output=True,
            check=False,
            timeout=10,
        )
        why = (
            f"{job.job_id}: a missing operand must be classified; observed "
            f"status {completed.returncode}, stdout {completed.stdout!r}, "
            f"stderr {completed.stderr!r}"
        )
        assert completed.returncode == 1, why
        assert completed.stdout == b"", why
        assert completed.stderr.startswith(b"input error:"), why
        assert b"Traceback" not in completed.stderr, why
