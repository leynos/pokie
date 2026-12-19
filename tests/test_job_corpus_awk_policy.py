"""Tests for the shared missing-awk policy across corpus execution paths.

The policy is shared by the parameterized alternative sweep and the behavioural
scenario steps, and it treats awk as required for both awk scripts and shell
scripts that invoke awk at a command position.
"""

import collections.abc as cabc
import functools
import importlib
import pathlib
import shutil

import pytest
from job_corpus import model
from job_corpus.adapters import process_runner
from steps.job_corpus_support import (
    ScenarioState,
    implementation_of,
    requires_awk,
    select_job,
    skip_without_awk,
)


def _shell_implementation(name: str) -> model.ScriptImplementation:
    """Return a shell implementation located at ``name``.

    Returns
    -------
    model.ScriptImplementation
        The shell script descriptor used by ``requires_awk``.
    """
    return model.ScriptImplementation(
        kind=model.ScriptKind.SHELL, path=pathlib.PurePosixPath(name)
    )


def _runner(
    corpus_root: pathlib.Path, executable: str | None
) -> process_runner.ProcessRunner:
    """Return a runner rooted at ``corpus_root`` with the named awk.

    Returns
    -------
    process_runner.ProcessRunner
        The runner used to resolve whether awk is available.
    """
    return process_runner.ProcessRunner(
        corpus_root=corpus_root, awk_executable=executable
    )


def _set_ci(monkeypatch: pytest.MonkeyPatch) -> None:
    """Enable continuous integration for a guard test."""
    monkeypatch.setenv("CI", "1")


def _assert_missing_awk_policy(
    monkeypatch: pytest.MonkeyPatch, call: cabc.Callable[[], None]
) -> None:
    """Assert a guarded call skips locally and fails when CI is set."""
    assert isinstance(call, cabc.Callable), "the guard test must pass a callable"
    monkeypatch.delenv("CI", raising=False)
    with pytest.raises(pytest.skip.Exception, match="awk not on PATH"):
        call()
    _set_ci(monkeypatch)
    with pytest.raises(
        pytest.fail.Exception, match="awk is required in continuous integration"
    ):
        call()


def test_requires_awk_classifies_corpus_implementations(
    repository_jobs: tuple[model.CorpusJob, ...], corpus_root: pathlib.Path
) -> None:
    """Awk scripts and awk-invoking shell pipelines need awk; other kinds do not."""
    counted = select_job(repository_jobs, "aggregate-status-counts")
    awk_script = implementation_of(counted, model.ScriptKind.AWK)
    shell_pipeline = implementation_of(counted, model.ScriptKind.SHELL)
    why = "an awk script must require awk"
    assert requires_awk(awk_script, corpus_root), why
    why = "a shell pipeline invoking awk must require awk"
    assert requires_awk(shell_pipeline, corpus_root), why

    filtered = select_job(repository_jobs, "filter-error-lines")
    shell_script = implementation_of(filtered, model.ScriptKind.SHELL)
    reference = implementation_of(filtered, model.ScriptKind.REFERENCE)
    why = "a shell script not invoking awk must not require awk"
    assert not requires_awk(shell_script, corpus_root), why
    why = "a reference oracle must not require awk"
    assert not requires_awk(reference, corpus_root), why


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        pytest.param(
            "LC_ALL=C awk '{ print }' \"$@\"\n", True, id="environment-prefix"
        ),
        pytest.param(
            "printf ready\nawk '{ print }' \"$@\"\n", True, id="newline-separated"
        ),
        pytest.param(
            "# leading comment\nawk '{ print }' \"$@\"\n", True, id="after-comment"
        ),
        pytest.param("printf '\n' awk\n", False, id="quoted-newline-not-separator"),
        pytest.param(
            "printf 'a\nb'\nawk '{ print }'\n", True, id="quoted-newline-content"
        ),
        pytest.param(
            "printf ready \\\nawk '{ print }' \"$@\"\n", False, id="line-continuation"
        ),
        pytest.param("cat \"$@\" | /usr/bin/awk '{ print }'\n", True, id="pipeline"),
        pytest.param("if true; then awk '{ print }'; fi\n", True, id="keyword"),
        pytest.param(
            'LC_ALL=C "${JOB_CORPUS_AWK:-awk}" \'{ print }\' "$@"\n',
            True,
            id="selected-awk-default",
        ),
        pytest.param(
            '"${JOB_CORPUS_AWK:-/usr/bin/awk}" \'{ print }\' "$@"\n',
            True,
            id="selected-awk-default-path",
        ),
        pytest.param(
            '"$JOB_CORPUS_AWK" \'{ print }\' "$@"\n',
            True,
            id="selected-awk-variable",
        ),
        pytest.param(
            '"${JOB_CORPUS_AWK}" \'{ print }\' "$@"\n',
            True,
            id="selected-awk-braces",
        ),
        pytest.param(
            '"${OTHER_TOOL:-awk}" \'{ print }\' "$@"\n',
            True,
            id="unrelated-default-awk",
        ),
        pytest.param(
            '"${ODD}" \'{ print }\' "$@"\n',
            False,
            id="unrelated-variable",
        ),
        pytest.param(
            '"$OTHER_TOOL" \'{ print }\' "$@"\n',
            False,
            id="unrelated-plain-variable",
        ),
        pytest.param("grep -E 'awk' \"$@\"\n", False, id="argument-not-command"),
        pytest.param(
            "# awk is documented only\nprintf '%s\\n' done\n", False, id="comment"
        ),
    ],
)
def test_requires_awk_inspects_shell_command_positions(
    tmp_path: pathlib.Path,
    source: str,
    expected: bool,  # ruff: ignore[boolean-type-hint-positional-argument] - pytest supplies parametrized values positionally
) -> None:
    """Only an awk command at a shell command position requires awk."""
    script = tmp_path / "probe.sh"
    script.write_text(source, encoding="utf-8")
    implementation = _shell_implementation(script.name)
    why = f"requires_awk must be {expected} for {source!r}"
    assert requires_awk(implementation, tmp_path) is expected, why


def test_script_inspection_ignores_missing_and_malformed_scripts(
    tmp_path: pathlib.Path,
) -> None:
    """A missing or unlexable shell script does not claim to require awk."""
    malformed = tmp_path / "malformed.sh"
    malformed.write_text("if true; then 'unterminated\n", encoding="utf-8")
    missing = _shell_implementation("missing.sh")
    broken = _shell_implementation(malformed.name)
    why = "a missing script needs no awk"
    assert not requires_awk(missing, tmp_path), why
    why = "an unlexable script needs no awk"
    assert not requires_awk(broken, tmp_path), why


@pytest.mark.parametrize(
    ("awk", "expected"),
    [
        pytest.param(None, {"LC_ALL": "C"}, id="without-awk"),
        pytest.param(
            "/opt/awk",
            {"LC_ALL": "C", "JOB_CORPUS_AWK": "/opt/awk"},
            id="with-awk",
        ),
    ],
)
def test_shell_environment_has_the_exact_allowlist(
    tmp_path: pathlib.Path,
    awk: str | None,
    expected: dict[str, str],
) -> None:
    """Shell children receive PATH, LC_ALL, and only a selected JOB_CORPUS_AWK."""
    script = tmp_path / "environment.sh"
    script.write_text(
        "env | sed 's/=.*//' | sort; printf '%s|%s\\n' "
        '"$LC_ALL" "${JOB_CORPUS_AWK-<unset>}"\n',
        encoding="utf-8",
    )
    case = model.JobCase(
        case_id="environment",
        tags=(),
        operands=("fixture.txt",),
        inputs=(model.InputFile(name="fixture.txt", content=b""),),
        expected=model.ExpectedOutcome(b"", 0, model.Failure.NONE),
        earliest_task="1.1.1",
    )
    outcome = _runner(tmp_path, awk).run(_shell_implementation(script.name), case)
    shell_added = {"PWD", "SHLVL", "_"}
    lines = outcome.stdout.decode().splitlines()
    names = set(lines[:-1])
    expected_names = set(expected) | {"PATH", "LC_ALL"}
    why = f"the shell environment keys must be {sorted(expected_names)}"
    assert names - shell_added == expected_names, why
    expected_awk = expected.get("JOB_CORPUS_AWK", "<unset>")
    assert lines[-1] == f"C|{expected_awk}", why
    assert outcome.stderr == b"", why
    assert outcome.exit_status == 0, why


def _controlled_path(
    tmp_path: pathlib.Path, name: str, *, has_failing_awk: bool
) -> pathlib.Path:
    """Create a PATH directory with the shell tools and optionally a failing awk.

    Returns
    -------
    pathlib.Path
        The directory containing symlinks to ``sh``, ``sort`` and ``uniq``.
    """
    directory = tmp_path / name
    directory.mkdir()
    tools = (
        ["sh", "sort", "uniq", "false"] if has_failing_awk else ["sh", "sort", "uniq"]
    )
    for tool in tools:
        resolved = shutil.which(tool)
        assert resolved is not None, f"the host must provide {tool}"
        (directory / tool).symlink_to(resolved)
    if has_failing_awk:
        (directory / "awk").symlink_to(directory / "false")
    return directory


def _counted_shell(
    repository_jobs: tuple[model.CorpusJob, ...],
    runner: process_runner.ProcessRunner,
) -> tuple[model.CorpusJob, model.ScriptImplementation, str]:
    """Return the counted shell job and the resolved selected awk.

    Returns
    -------
    tuple[model.CorpusJob, model.ScriptImplementation, str]
        The job, its shell alternative, and the absolute selected awk.
    """
    job = select_job(repository_jobs, "aggregate-status-counts")
    shell = implementation_of(job, model.ScriptKind.SHELL)
    skip_without_awk(job, shell, runner)
    executable = runner.awk_executable
    assert executable is not None, "the guard must reject a missing awk"
    selected = shutil.which(executable)
    assert selected is not None, f"the selected awk {executable!r} must resolve"
    return job, shell, selected


def _assert_shell_pipeline_matches(
    runner: process_runner.ProcessRunner,
    job: model.CorpusJob,
    shell: model.ScriptImplementation,
) -> None:
    """Run the shell pipeline on its first case and assert the expected outcome."""
    case = job.cases[0]
    outcome = runner.run(shell, case)
    why = (
        f"the shell pipeline using {runner.awk_executable!r} must match {case.case_id}"
    )
    assert outcome.stdout == case.expected.stdout, why
    assert outcome.exit_status == case.expected.exit_status, why
    assert outcome.stderr == b"", why


def test_shell_pipeline_uses_selected_awk(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: pathlib.Path,
    repository_jobs: tuple[model.CorpusJob, ...],
    process_runner_instance: process_runner.ProcessRunner,
) -> None:
    """The shell pipeline runs the selected awk with another or no PATH awk."""
    job, shell, selected = _counted_shell(repository_jobs, process_runner_instance)
    for variant, has_failing_awk in (
        ("different-awk", True),
        ("no-awk", False),
    ):
        directory = _controlled_path(tmp_path, variant, has_failing_awk=has_failing_awk)
        monkeypatch.setenv("PATH", str(directory))
        _set_ci(monkeypatch)
        runner = _runner(process_runner_instance.corpus_root, selected)
        skip_without_awk(job, shell, runner)
        _assert_shell_pipeline_matches(runner, job, shell)


def test_skip_without_awk_honours_ci_for_awk_and_shell(
    monkeypatch: pytest.MonkeyPatch,
    repository_jobs: tuple[model.CorpusJob, ...],
    corpus_root: pathlib.Path,
) -> None:
    """Missing awk skips locally and fails under CI for both awk-dependent kinds."""
    runner = _runner(corpus_root, None)
    targets = (
        ("filter-error-lines", model.ScriptKind.AWK),
        ("aggregate-status-counts", model.ScriptKind.SHELL),
    )
    for job_id, kind in targets:
        job = select_job(repository_jobs, job_id)
        implementation = implementation_of(job, kind)
        _assert_missing_awk_policy(
            monkeypatch,
            functools.partial(skip_without_awk, job, implementation, runner),
        )


def test_skip_without_awk_allows_available_awk_and_non_awk_implementations(
    monkeypatch: pytest.MonkeyPatch,
    repository_jobs: tuple[model.CorpusJob, ...],
    corpus_root: pathlib.Path,
) -> None:
    """An available awk or a non-awk implementation is never skipped or failed."""
    _set_ci(monkeypatch)
    unavailable = _runner(corpus_root, None)
    available = _runner(corpus_root, "/usr/bin/awk")
    filtered = select_job(repository_jobs, "filter-error-lines")
    skip_without_awk(
        filtered, implementation_of(filtered, model.ScriptKind.AWK), available
    )
    skip_without_awk(
        filtered, implementation_of(filtered, model.ScriptKind.SHELL), unavailable
    )
    skip_without_awk(
        filtered, implementation_of(filtered, model.ScriptKind.REFERENCE), unavailable
    )


def test_alternative_sweep_honours_ci(
    monkeypatch: pytest.MonkeyPatch,
    repository_jobs: tuple[model.CorpusJob, ...],
    corpus_root: pathlib.Path,
) -> None:
    """The parameterized alternative test applies the guard to shell-with-awk."""
    alternatives = importlib.import_module("test_job_corpus_alternatives")
    job = select_job(repository_jobs, "aggregate-status-counts")
    shell = implementation_of(job, model.ScriptKind.SHELL)
    runner = _runner(corpus_root, None)
    _assert_missing_awk_policy(
        monkeypatch,
        functools.partial(
            alternatives.test_alternative_agrees_or_declares_divergence,
            job,
            job.cases[0],
            shell,
            runner,
        ),
    )


def test_scenario_run_awk_honours_ci(
    monkeypatch: pytest.MonkeyPatch,
    repository_jobs: tuple[model.CorpusJob, ...],
    corpus_root: pathlib.Path,
) -> None:
    """The behavioural awk step applies the same guard and records no outcome."""
    scenarios = importlib.import_module("test_job_corpus_scenarios")
    job = select_job(repository_jobs, "filter-error-lines")
    state = ScenarioState(job=job)
    runner = _runner(corpus_root, None)
    _assert_missing_awk_policy(
        monkeypatch, functools.partial(scenarios.run_awk, state, runner)
    )
    assert not state.outcomes, "a refused awk step must not record an outcome"
