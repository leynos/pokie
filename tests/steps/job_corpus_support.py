"""Shared state, value builders, and guards for the job corpus scenarios.

The helpers keep each scenario module within the file-size limit.
"""

import dataclasses
import os
import shlex
import typing as typ

import pytest
from job_corpus import findings, model, ports

if typ.TYPE_CHECKING:
    import collections.abc as cabc
    import pathlib

    from job_corpus.adapters import process_runner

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


_AWK_COMMAND_NAMES = frozenset({"awk", "gawk", "mawk"})
"""Command names whose presence makes a shell script depend on awk."""

_INSPECTION_FAILURES = (OSError, UnicodeDecodeError, ValueError)
"""What reading or lexing a shell script raises, named for the lint parser."""

_SHELL_COMMAND_SEPARATORS = frozenset({"&", "&&", "(", ")", ";", "|", "||", "{"})
"""Shell tokens that start a new command position."""

_SHELL_COMMAND_KEYWORDS = frozenset({
    "!",
    "do",
    "elif",
    "else",
    "if",
    "then",
    "until",
    "while",
})
"""Shell keywords that introduce another command position."""


def _is_environment_assignment(token: str) -> bool:
    """Return whether a shell word assigns an environment variable.

    Parameters
    ----------
    token : str
        One word from a shell script.

    Returns
    -------
    bool
        ``True`` for a ``NAME=value`` assignment prefix.
    """
    name, separator, _ = token.partition("=")
    return bool(separator) and name.isidentifier()


def _shell_commands(tokens: list[str]) -> cabc.Iterator[str]:
    """Yield the command word of each simple command in a shell script.

    Parameters
    ----------
    tokens : list[str]
        The script's shell words, including operator tokens.

    Yields
    ------
    str
        Each command name at a command position, after skipping leading
        environment assignments.
    """
    expect_command = True
    for token in tokens:
        if token in _SHELL_COMMAND_SEPARATORS or token in _SHELL_COMMAND_KEYWORDS:
            expect_command = True
            continue
        if not expect_command or _is_environment_assignment(token):
            continue
        yield token
        expect_command = False


def _awk_command(command: str) -> str:
    """Return the tool a shell command word names, including expansions.

    Returns
    -------
    str
        The command name the shell word invokes.
    """
    if command.startswith("${") and command.endswith("}"):
        variable, separator, default = command[2:-1].partition(":-")
        if separator:
            return default.rsplit("/", 1)[-1]
        return "awk" if variable in {"JOB_CORPUS_AWK", "AWK"} else command
    if command.startswith("$") and command[1:] in {"JOB_CORPUS_AWK", "AWK"}:
        return "awk"
    return command.rsplit("/", 1)[-1]


def _script_invokes_awk(script: pathlib.Path) -> bool:
    """Return whether a shell script runs awk at a command position.

    Parameters
    ----------
    script : pathlib.Path
        The shell script to inspect.

    Returns
    -------
    bool
        ``True`` when an unquoted command word invokes awk.
    """
    try:
        source = script.read_text(encoding="utf-8")
        lexer = shlex.shlex(source, posix=True, punctuation_chars="();<>|&")
        lexer.whitespace_split = True
        tokens = list(lexer)
    except _INSPECTION_FAILURES:
        return False
    return any(
        _awk_command(command) in _AWK_COMMAND_NAMES
        for command in _shell_commands(tokens)
    )


def requires_awk(
    implementation: model.ScriptImplementation, corpus_root: pathlib.Path
) -> bool:
    """Return whether running an implementation needs awk on the host.

    Parameters
    ----------
    implementation : model.ScriptImplementation
        The executable alternative to classify.
    corpus_root : pathlib.Path
        The directory the implementation paths are relative to.

    Returns
    -------
    bool
        ``True`` for an awk script or a shell script that invokes awk.
    """
    if implementation.kind is model.ScriptKind.AWK:
        return True
    if implementation.kind is not model.ScriptKind.SHELL:
        return False
    return _script_invokes_awk(corpus_root / implementation.path)


def skip_without_awk(
    job: model.CorpusJob,
    implementation: model.ScriptImplementation,
    runner: process_runner.ProcessRunner,
) -> None:
    """Skip a run whose awk is missing, unless CI reports that as a failure.

    Parameters
    ----------
    job : model.CorpusJob
        The job whose alternative is about to run.
    implementation : model.ScriptImplementation
        The alternative about to be run.
    runner : process_runner.ProcessRunner
        The runner that resolves the host awk.
    """
    if not requires_awk(implementation, runner.corpus_root) or runner.awk_executable:
        return
    if os.environ.get("CI"):
        pytest.fail(f"{job.job_id}: awk is required in continuous integration")
    pytest.skip("awk not on PATH")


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
