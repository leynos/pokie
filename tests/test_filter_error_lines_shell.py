"""Containment and failure controls for the filter-error-lines shell filter.

The shell alternative reads each operand through POSIX `od`, so it does not
need a temporary file and must propagate an `od` failure even after partial
input has been received. The fake `od` control writes matching record bytes
before failing, so a masked status would be visible as a false success.
"""

import os
import subprocess  # ruff: ignore[suspicious-subprocess-import] - its argument list is fixed and shell=False.
import typing as typ

from job_corpus import model
from steps.job_corpus_support import implementation_of, select_job

if typ.TYPE_CHECKING:
    import pathlib

    import pytest
    from job_corpus.adapters import process_runner


def _shell_filter_script(
    repository_jobs: tuple[model.CorpusJob, ...], corpus_root: pathlib.Path
) -> pathlib.Path:
    """Return the repository shell filter script under test.

    Returns
    -------
    pathlib.Path
        The path of the `filter-error-lines` shell alternative.
    """
    job = select_job(repository_jobs, "filter-error-lines")
    shell = implementation_of(job, model.ScriptKind.SHELL)
    return corpus_root / shell.path


def _outcome_message(
    requirement: str, completed: subprocess.CompletedProcess[bytes]
) -> str:
    """Describe an unexpected shell filter outcome for an assertion.

    Returns
    -------
    str
        The requirement followed by the observed status and streams.
    """
    return (
        f"{requirement}; observed status {completed.returncode}, stdout "
        f"{completed.stdout!r}, stderr {completed.stderr!r}"
    )


def _run_shell_filter(
    script: pathlib.Path,
    operands: tuple[str, ...],
    *,
    cwd: pathlib.Path,
    tmpdir: pathlib.Path | None = None,
) -> subprocess.CompletedProcess[bytes]:
    """Run the shell filter directly with a controlled environment.

    Returns
    -------
    subprocess.CompletedProcess[bytes]
        The completed process with captured stdout and stderr.
    """
    env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "LC_ALL": "C"}
    if tmpdir is not None:
        env["TMPDIR"] = str(tmpdir)
    return subprocess.run(  # ruff: ignore[subprocess-without-shell-equals-true] - fixed argument list, no shell.
        ["/bin/sh", str(script), *operands],
        cwd=cwd,
        env=env,
        capture_output=True,
        check=False,
        timeout=10,
    )


def test_filter_error_lines_shell_leaves_run_and_temp_directories_empty(
    tmp_path: pathlib.Path,
    repository_jobs: tuple[model.CorpusJob, ...],
    corpus_root: pathlib.Path,
) -> None:
    """The byte filter writes no files beside its operand or in TMPDIR."""
    script = _shell_filter_script(repository_jobs, corpus_root)
    work = tmp_path / "work"
    scratch = tmp_path / "tmp"
    work.mkdir()
    scratch.mkdir()
    operand = tmp_path / "events.log"
    operand.write_bytes(b"ERROR one\r\nINFO two\r\n")
    before = sorted(path.name for path in tmp_path.iterdir())
    completed = _run_shell_filter(script, (str(operand),), cwd=work, tmpdir=scratch)
    why = _outcome_message(
        "the shell filter must reproduce its output without creating temporary files",
        completed,
    )
    assert completed.returncode == 0, why
    assert completed.stdout == b"ERROR one\n", why
    assert completed.stderr == b"", why
    after = sorted(path.name for path in tmp_path.iterdir())
    assert after == before, why
    assert not list(work.iterdir()), why
    assert not list(scratch.iterdir()), why


def test_filter_error_lines_shell_rejects_a_missing_operand(
    tmp_path: pathlib.Path,
    repository_jobs: tuple[model.CorpusJob, ...],
    corpus_root: pathlib.Path,
) -> None:
    """A missing operand produces a non-zero status and no stdout."""
    script = _shell_filter_script(repository_jobs, corpus_root)
    missing = tmp_path / "missing.log"
    completed = _run_shell_filter(script, (str(missing),), cwd=tmp_path)
    why = _outcome_message("a missing operand must fail without output", completed)
    assert completed.returncode != 0, why
    assert completed.stdout == b"", why
    assert completed.stderr != b"", why


def test_filter_error_lines_shell_matches_ascii_word_boundaries(
    tmp_path: pathlib.Path,
    repository_jobs: tuple[model.CorpusJob, ...],
    corpus_root: pathlib.Path,
) -> None:
    """The shell matcher accepts bracketed ERROR and rejects ERROR_code."""
    script = _shell_filter_script(repository_jobs, corpus_root)
    operand = tmp_path / "events.log"
    operand.write_bytes(b"[ERROR] bracketed\nERROR_code joined\nERROR valid\n")
    completed = _run_shell_filter(script, (str(operand),), cwd=tmp_path)
    why = _outcome_message(
        "the shell matcher must accept [ERROR] and reject ERROR_code", completed
    )
    assert completed.returncode == 0, why
    assert completed.stdout == b"[ERROR] bracketed\nERROR valid\n", why
    assert completed.stderr == b"", why


def test_filter_error_lines_shell_propagates_od_failure_after_partial_output(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: pathlib.Path,
    repository_jobs: tuple[model.CorpusJob, ...],
    process_runner_instance: process_runner.ProcessRunner,
) -> None:
    """An od that prints a matching record and then fails cannot be exit zero."""
    job = select_job(repository_jobs, "filter-error-lines")
    shell = implementation_of(job, model.ScriptKind.SHELL)
    binary = tmp_path / "bin"
    binary.mkdir()
    fake_od = binary / "od"
    fake_od.write_text(
        "#!/bin/sh\nprintf '69 82 82 79 82 10\\n'\nexit 2\n", encoding="utf-8"
    )
    fake_od.chmod(0o755)
    monkeypatch.setenv("PATH", f"{binary}{os.pathsep}{os.environ.get('PATH', '')}")
    case = next(case for case in job.cases if case.case_id == "mixed-levels")
    outcome = process_runner_instance.run(shell, case)
    why = (
        "a failing od stage must not be hidden after partial output; observed "
        f"status {outcome.exit_status}, stdout {outcome.stdout!r}, stderr "
        f"{outcome.stderr!r}"
    )
    assert outcome.exit_status == 2, why
    assert outcome.stdout == b"", why
    assert outcome.stderr == b"", why
