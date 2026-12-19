"""CI and missing-awk policy guards for job corpus alternatives.

The helpers decide whether an implementation needs awk and enforce the
local-skip and continuous-integration failure policy for corpus scenarios.
"""

import collections.abc as cabc
import os
import pathlib
import typing as typ

import pytest
from job_corpus import model, ports

from steps.shell_awk import AwkInspection, script_invokes_awk

if typ.TYPE_CHECKING:
    from job_corpus.adapters import process_runner


def set_ci(monkeypatch: pytest.MonkeyPatch) -> None:
    """Enable continuous integration for a guard test.

    Parameters
    ----------
    monkeypatch : pytest.MonkeyPatch
        The fixture that adjusts the process environment.
    """
    monkeypatch.setenv("CI", "1")


def clear_ci(monkeypatch: pytest.MonkeyPatch) -> None:
    """Disable continuous integration for a guard test.

    Parameters
    ----------
    monkeypatch : pytest.MonkeyPatch
        The fixture that adjusts the process environment.
    """
    monkeypatch.delenv("CI", raising=False)


def assert_missing_awk_policy(
    monkeypatch: pytest.MonkeyPatch, call: cabc.Callable[[], None]
) -> None:
    """Assert a guarded call skips locally and fails when CI is set.

    Parameters
    ----------
    monkeypatch : pytest.MonkeyPatch
        The fixture that adjusts the CI environment variable.
    call : collections.abc.Callable[[], None]
        The guarded operation to invoke in each environment.
    """
    assert isinstance(call, cabc.Callable), "the guard test must pass a callable"
    clear_ci(monkeypatch)
    with pytest.raises(pytest.skip.Exception, match="awk not on PATH"):
        call()
    set_ci(monkeypatch)
    with pytest.raises(
        pytest.fail.Exception, match="awk is required in continuous integration"
    ):
        call()


def shell_implementation(name: str) -> model.ScriptImplementation:
    """Return a shell implementation descriptor for a script path.

    Parameters
    ----------
    name : str
        The script's path relative to the corpus root.

    Returns
    -------
    model.ScriptImplementation
        The shell implementation descriptor.
    """
    return model.ScriptImplementation(
        kind=model.ScriptKind.SHELL, path=pathlib.PurePosixPath(name)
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

    Raises
    ------
    ports.EvidenceFormatError
        If a shell script cannot be read or tokenized for inspection.
    """
    if implementation.kind is model.ScriptKind.AWK:
        return True
    if implementation.kind is not model.ScriptKind.SHELL:
        return False
    inspection = script_invokes_awk(corpus_root / implementation.path)
    if inspection is AwkInspection.UNINSPECTABLE:
        message = (
            "the shell script could not be read or tokenized to determine "
            "whether it needs awk"
        )
        raise ports.EvidenceFormatError(message, path=implementation.path, key="path")
    return inspection is AwkInspection.REQUIRED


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
