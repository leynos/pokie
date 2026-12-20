"""Host evidence for scope (SCOPE-1, SCOPE-2, SCOPE-4, SCOPE-5, SCOPE-7).

Runs real CPython subprocesses for the scope probes declared in the repository
register and exercises annotation, module-level, and driver-namespace rules.
The `probe_runner` and `toml_register` adapters supply the declared probes;
the tests also check that `__main__`, pickling, and `argv`/`sys.path` behave
as the scope contract requires.
"""

import builtins
import json
import os
import pathlib
import subprocess  # ruff: ignore[suspicious-subprocess-import] - argv and sys.path require a real interpreter process.
import sys
import types
import typing as typ

import pytest
from contract_ratification.adapters import probe_runner, toml_register
from job_corpus.adapters import process_runner

if typ.TYPE_CHECKING:  # pragma: no cover - type-checking imports only.
    from contract_ratification import model

REPOSITORY_ROOT = pathlib.Path(__file__).resolve().parents[1]
"""The checkout root, where the register and probe scripts live."""

REGISTER_RELATIVE = pathlib.PurePosixPath("tests/contract_ratification/register.toml")
"""The repository ratification register, relative to the checkout root."""

SCOPE_PROBE_IDS = ("PRB-SCOPE-MODULE", "PRB-SCOPE-DICT", "PRB-SCOPE-MP-FORK")
"""The scope probes declared in the repository register."""

_ONE_UNIT_SOURCE = """\
from __future__ import annotations

preamble_total: int


def preamble_fn(value: int) -> str:
    return str(value)


for _record in (1,):
    loop_value: bytes


section_total: float


def section_fn(value: float) -> int:
    return int(value)
"""
"""A single compilation unit with preamble, loop, and section annotations."""

_REJECTED_STATEMENTS = (
    ("return 1\n", "outside function"),
    ("yield 1\n", "outside function"),
    ("await value\n", "outside function"),
    ("async for item in ():\n    pass\n", "outside async function"),
    ("async with manager:\n    pass\n", "outside async function"),
    ("nonlocal value\n", "not allowed at module level"),
)
"""Module-level statements Python rejects, with their diagnostic fragment."""

_DRIVER_ASSIGNMENTS = (
    ("__pokie_internal", 1),
    ("NR", 5),
    ("NF", 6),
    ("FNR", 7),
    ("FILENAME", 8),
    ("FIELDS", 9),
    ("MATCH", 10),
    ("next", 11),
    ("exit", 12),
    ("quit", 13),
    ("FS", 14),
)
"""Reserved names and the values a preamble can assign to them at runtime."""

_READY_SOURCE = (
    "import json\n"
    "import sys\n"
    "import scope_helper\n"
    "print(json.dumps({'argv': sys.argv, 'path0': sys.path[0], "
    "'helper': scope_helper.VALUE}))\n"
)
"""A script that reports its argv, sys.path[0], and imported helper value."""


def _program_module() -> types.ModuleType:
    """Return a fresh module object shaped like the SCOPE-1 program namespace.

    Returns
    -------
    types.ModuleType
    """
    module = types.ModuleType("__main__")
    module.__spec__ = None
    module.__loader__ = None
    module.__dict__["__builtins__"] = builtins
    return module


def _execute(module: types.ModuleType, source: str, filename: str) -> None:
    """Compile and run one fixed experiment in the program namespace.

    Parameters
    ----------
    module : types.ModuleType
        The fresh program module whose dictionary is the globals mapping.
    source : str
        The fixed source text to compile.
    filename : str
        The synthetic filename to compile the source under.
    """
    exec(compile(source, filename, "exec"), module.__dict__)  # ruff: ignore[exec-builtin] - runs fixed host evidence.


_EXPECTED_SCOPE_STDOUT = {
    "PRB-SCOPE-MODULE": "pickled\n",
    "PRB-SCOPE-DICT": "PicklingError\n",
    "PRB-SCOPE-MP-FORK": "pool [9]\n",
}
"""The stdout each scope probe produces when it is not skipped."""


def _scope_probes() -> dict[str, model.Probe]:
    """Return the scope probes declared in the repository register.

    Returns
    -------
    dict[str, model.Probe]
    """
    register = toml_register.load_register_file(
        REPOSITORY_ROOT / REGISTER_RELATIVE, REGISTER_RELATIVE
    )
    probes = {probe.id: probe for probe in register.probes}
    return {probe_id: probes[probe_id] for probe_id in SCOPE_PROBE_IDS}


def _scope_probe_outcomes(
    *, host_is_posix: bool = True
) -> tuple[dict[str, model.Probe], dict[str, model.ProbeOutcome]]:
    """Run the scope probes declared in the repository register.

    Parameters
    ----------
    host_is_posix : bool
        Whether the runner may execute POSIX-only probes.

    Returns
    -------
    tuple[dict[str, model.Probe], dict[str, model.ProbeOutcome]]
        The declared scope probes and their observed outcomes.
    """
    probes = _scope_probes()
    runner = probe_runner.CorpusProbeRunner(
        process_runner.ProcessRunner(corpus_root=REPOSITORY_ROOT),
        host_is_posix=host_is_posix,
    )
    outcomes = {probe_id: runner.run(probes[probe_id]) for probe_id in SCOPE_PROBE_IDS}
    return probes, outcomes


def _assert_scope_outcome(
    probe: model.Probe, outcome: model.ProbeOutcome, expected_stdout: str
) -> None:
    """Assert that one scope outcome matches or carries its declared skip.

    Parameters
    ----------
    probe : model.Probe
        The declared scope probe.
    outcome : model.ProbeOutcome
        The observed run outcome.
    expected_stdout : str
        The stdout expected when the probe runs.
    """
    why = f"{probe.id}: {outcome!r}"
    if outcome.skipped_reason:
        assert probe.skip_reason, why
        assert outcome.skipped_reason == probe.skip_reason, why
        assert not outcome.stdout, why
        assert outcome.exit_status == 0, why
        assert not outcome.timed_out, why
        return
    assert outcome.stdout == expected_stdout, why
    assert outcome.exit_status == 0, why
    assert not outcome.timed_out, why


def _assert_scope_outcomes(
    probes: dict[str, model.Probe], outcomes: dict[str, model.ProbeOutcome]
) -> None:
    """Assert that every scope outcome matches its declaration.

    Parameters
    ----------
    probes : dict[str, model.Probe]
        The declared scope probes.
    outcomes : dict[str, model.ProbeOutcome]
        The observed run outcomes.
    """
    why = f"scope probe outcomes: {outcomes!r}"
    assert set(outcomes) == set(_EXPECTED_SCOPE_STDOUT), why
    assert set(probes) == set(_EXPECTED_SCOPE_STDOUT), why
    for probe_id, expected_stdout in _EXPECTED_SCOPE_STDOUT.items():
        _assert_scope_outcome(probes[probe_id], outcomes[probe_id], expected_stdout)


def test_registered_main_module_pickles() -> None:
    """The registered program module pickles; a plain dict does not."""
    module = _program_module()
    why = "the program namespace must match the SCOPE-1 module attributes"
    assert module.__name__ == "__main__", why
    assert module.__spec__ is None, why
    assert module.__loader__ is None, why
    assert module.__dict__["__builtins__"] is builtins, why
    assert "__file__" not in module.__dict__, why

    probes, outcomes = _scope_probe_outcomes()
    _assert_scope_outcomes(probes, outcomes)


def test_scope_fork_probe_skips_on_a_simulated_non_posix_host() -> None:
    """A non-POSIX host returns the declared skip for the POSIX-only probe."""
    probes, outcomes = _scope_probe_outcomes(host_is_posix=False)
    fork_id = "PRB-SCOPE-MP-FORK"
    fork_probe = probes[fork_id]
    fork_outcome = outcomes[fork_id]
    assert fork_probe.platform.value == "posix", f"{fork_id}: {fork_probe!r}"
    assert fork_probe.skip_reason, f"{fork_id} must declare a skip reason"
    assert fork_outcome.skipped_reason == fork_probe.skip_reason, (
        f"{fork_id}: {fork_outcome!r}"
    )
    _assert_scope_outcomes(probes, outcomes)


def test_one_unit_keeps_all_annotations() -> None:
    """One compilation unit keeps preamble, loop, and section annotations."""
    module = _program_module()
    _execute(module, _ONE_UNIT_SOURCE, "<one-unit>")
    annotations = typ.cast("dict[str, object]", module.__annotations__)
    why = f"one unit must keep every annotation: {annotations!r}"
    expected_annotations = {
        "preamble_total": "int",
        "loop_value": "bytes",
        "section_total": "float",
    }
    assert annotations == expected_annotations, why
    for function_name, expected in (
        ("preamble_fn", {"value": "int", "return": "str"}),
        ("section_fn", {"value": "float", "return": "int"}),
    ):
        function = module.__dict__[function_name]
        actual = function.__annotations__
        assert actual == expected, f"{function_name} annotations: {actual!r}"
    with pytest.raises(SyntaxError):
        compile("value = 1\nfrom __future__ import annotations\n", "<late>", "exec")


def test_two_units_lose_preamble_annotations() -> None:
    """Separate compilation units overwrite the module's annotation thunk."""
    module = _program_module()
    _execute(module, "preamble_total: int\n", "<preamble>")
    _execute(module, "section_total: float\n", "<section>")
    annotations = typ.cast("dict[str, object]", module.__annotations__)
    why = f"two units must keep only the second unit's annotations: {annotations!r}"
    assert annotations == {"section_total": float}, why
    assert "preamble_total" not in annotations, why

    split = _program_module()
    _execute(
        split,
        "from __future__ import annotations\npreamble_total: int\n",
        "<preamble>",
    )
    _execute(
        split,
        "def section_fn(value: float) -> int:\n    return int(value)\n",
        "<section>",
    )
    function = split.__dict__["section_fn"]
    why = "a future import in one unit must not apply to a separate unit"
    assert function.__annotations__ == {"value": float, "return": int}, why


def test_module_level_rejects_function_statements() -> None:
    """Function-only statements are static errors at section level."""
    for source, fragment in _REJECTED_STATEMENTS:
        with pytest.raises(SyntaxError) as raised:
            compile(source, "<section>", "exec")
        why = f"{source!r} must report a SyntaxError containing {fragment!r}"
        assert fragment in raised.value.msg, why
    module = _program_module()
    _execute(module, "global counter\ncounter = 5\n", "<section>")
    assert module.__dict__["counter"] == 5, "global must bind a program global"
    compile("def action():\n    return 1\n", "<action>", "exec")


def test_driver_names_are_writable_globals() -> None:
    """Reserved driver names are ordinary writable globals at runtime."""
    module = _program_module()
    for name, value in _DRIVER_ASSIGNMENTS:
        _execute(module, f"{name} = {value}\n", "<preamble>")
        why = f"{name} must be writable as a program global"
        assert module.__dict__[name] == value, why


def _run_python(
    arguments: list[str], cwd: pathlib.Path
) -> subprocess.CompletedProcess[str]:
    """Run the current interpreter with an allowlisted environment.

    Returns
    -------
    subprocess.CompletedProcess[str]
    """
    environment = {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "LC_ALL": "C.UTF-8",
    }
    return subprocess.run(  # ruff: ignore[subprocess-without-shell-equals-true] - resolved interpreter, literal arguments, no shell.
        [sys.executable, *arguments],
        cwd=cwd,
        env=environment,
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )


def test_program_argv_and_path(tmp_path: pathlib.Path) -> None:
    """File and inline programs receive Python's argv and search path."""
    program_dir = tmp_path / "programs"
    other_dir = tmp_path / "elsewhere"
    program_dir.mkdir()
    other_dir.mkdir()
    (program_dir / "scope_helper.py").write_text(
        "VALUE = 'program'\n", encoding="utf-8"
    )
    (other_dir / "scope_helper.py").write_text("VALUE = 'cwd'\n", encoding="utf-8")
    script = program_dir / "program.py"
    script.write_text(_READY_SOURCE, encoding="utf-8")

    file_run = _run_python([str(script), "alpha", "beta"], cwd=other_dir)
    assert file_run.returncode == 0, f"file program failed: {file_run.stderr}"
    file_data = json.loads(file_run.stdout)
    why = f"file program observed {file_data!r}"
    assert file_data["argv"] == [str(script), "alpha", "beta"], why
    assert pathlib.Path(file_data["path0"]).resolve() == program_dir.resolve(), why
    assert file_data["helper"] == "program", why

    inline_run = _run_python(["-c", _READY_SOURCE, "gamma"], cwd=other_dir)
    assert inline_run.returncode == 0, f"inline program failed: {inline_run.stderr}"
    inline_data = json.loads(inline_run.stdout)
    why = f"inline program observed {inline_data!r}"
    assert inline_data["argv"] == ["-c", "gamma"], why
    assert (other_dir / inline_data["path0"]).resolve() == other_dir.resolve(), why
    assert inline_data["helper"] == "cwd", why
