"""Inspection tests for shell command positions that invoke awk.

The shared missing-awk guard inspects shell scripts as text. These tests cover
the corpus classification and the shell syntax forms that do and do not place
an awk invocation at a command position, including quoted command
substitutions.
"""

import functools
import pathlib
import tempfile

import hypothesis as hyp
import pytest
from hypothesis import strategies as st
from job_corpus import model, ports
from job_corpus.adapters import process_runner
from steps.job_corpus_policy import (
    assert_missing_awk_policy,
    requires_awk,
    shell_implementation,
    skip_without_awk,
)
from steps.job_corpus_support import (
    implementation_of,
    select_job,
)
from steps.shell_awk import AwkInspection, script_invokes_awk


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
        pytest.param(
            'result="$(awk \'{print}\' "$@")"; printf \'%s\\n\' "$result"\n',
            True,
            id="quoted-substitution-assignment",
        ),
        pytest.param(
            "printf '%s\\n' \"$(awk '{print}' \"$@\")\"\n",
            True,
            id="quoted-substitution-argument",
        ),
        pytest.param(
            "echo \"`awk '{print}'`\"\n", True, id="quoted-backtick-substitution"
        ),
        pytest.param(
            "result=\"$(printf '%s' \"$(awk '{print}')\")\"\n",
            True,
            id="quoted-nested-substitution",
        ),
        pytest.param(
            'echo "$(printf ready)"\n',
            False,
            id="quoted-substitution-without-awk",
        ),
        pytest.param(
            "echo '$(awk \"{print}\")'\n",
            False,
            id="single-quoted-substitution-literal",
        ),
        pytest.param(
            "# $(awk '{print}')\nprintf done\n",
            False,
            id="quoted-substitution-in-comment",
        ),
        pytest.param("grep -E 'awk' \"$@\"\n", False, id="argument-not-command"),
        pytest.param(
            "# awk is documented only\nprintf '%s\\n' done\n", False, id="comment"
        ),
        pytest.param(
            "echo \"a\\\nb\"\nawk '{ print }'\n",
            True,
            id="quoted-line-continuation",
        ),
        pytest.param(
            'printf "a\\"b"\nawk \'{ print }\'\n',
            True,
            id="escaped-quote-in-double-quotes",
        ),
        pytest.param("printf \\a\n", False, id="escaped-character-word"),
        pytest.param(
            "echo x#$(awk '{print}')\n",
            True,
            id="substitution-after-word-hash",
        ),
        pytest.param(
            "result=\"$(printf ok # )\nawk 'BEGIN { print 1 }'\n)\"; "
            "printf '%s\\n' \"$result\"\n",
            True,
            id="comment-inside-substitution",
        ),
        pytest.param(
            "printf '%s\\n' if awk\n",
            False,
            id="keyword-argument-not-command",
        ),
        pytest.param(
            "result=\"$(printf '%s' \"can't\"; awk 'BEGIN { print 1 }')\"; "
            "printf '%s\\n' \"$result\"\n",
            True,
            id="unbalanced-outer-quotes-substitution",
        ),
        pytest.param(
            'result="$(printf \'%s\' "can\'t")"; printf \'%s\\n\' "$result"\n',
            False,
            id="independently-quoted-substitution",
        ),
        pytest.param(
            "result=\"$(printf '%s' \"can't\")\"; awk 'BEGIN { print 1 }'\n",
            True,
            id="awk-after-independently-quoted-substitution",
        ),
    ],
)
def test_requires_awk_inspects_shell_command_positions(
    tmp_path: pathlib.Path,
    source: str,
    expected: bool,  # ruff: ignore[boolean-annotated-positional-parameter] - pytest supplies parametrized values positionally
) -> None:
    """Only an awk command at a shell command position requires awk."""
    script = tmp_path / "probe.sh"
    script.write_text(source, encoding="utf-8")
    implementation = shell_implementation(script.name)
    why = f"requires_awk must be {expected} for {source!r}"
    assert requires_awk(implementation, tmp_path) is expected, why


def test_script_inspection_reports_missing_script(tmp_path: pathlib.Path) -> None:
    """A missing script is uninspectable and fails with a clear error."""
    missing = shell_implementation("missing.sh")
    with pytest.raises(ports.EvidenceFormatError, match="could not be read") as error:
        requires_awk(missing, tmp_path)
    why = "the diagnostic must name the missing script"
    assert "missing.sh" in str(error.value), why


@pytest.mark.parametrize(
    "source",
    [
        pytest.param('echo "abc\\', id="trailing-backslash-in-quote"),
        pytest.param("printf done \\", id="trailing-backslash"),
        pytest.param("echo 'unterminated", id="unterminated-single-quote"),
        pytest.param("echo $(printf ok\n", id="unterminated-substitution"),
        pytest.param("echo `printf ok\n", id="unterminated-backtick-substitution"),
    ],
)
def test_script_inspection_reports_unlexable_shell(
    tmp_path: pathlib.Path, source: str
) -> None:
    """An unlexable script is explicitly uninspectable, never silently awk-free."""
    script = tmp_path / "malformed.sh"
    script.write_text(source, encoding="utf-8")
    why = f"malformed source {source!r} must be uninspectable"
    assert script_invokes_awk(script) is AwkInspection.UNINSPECTABLE, why
    with pytest.raises(ports.EvidenceFormatError, match="could not be read"):
        requires_awk(shell_implementation(script.name), tmp_path)


@hyp.given(source=st.text())
@hyp.example(source="awk '{ print }'\n")
@hyp.example(source="echo \"$(awk '{ print }')\"\n")
@hyp.example(source="echo '$(awk)'\n# awk\n")
@hyp.example(source='echo "unterminated\n')
def test_script_inspection_classifies_arbitrary_text(source: str) -> None:
    """Arbitrary script text yields one of the three inspection values."""
    with tempfile.TemporaryDirectory() as directory:
        script = pathlib.Path(directory) / "probe.sh"
        script.write_text(source, encoding="utf-8")
        result = script_invokes_awk(script)
    why = f"script_invokes_awk must classify {source!r}; got {result!r}"
    assert isinstance(result, AwkInspection), why


def test_commented_substitution_guard_honours_ci(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: pathlib.Path,
    repository_jobs: tuple[model.CorpusJob, ...],
) -> None:
    """The commented example is refused locally and fails in CI without awk."""
    script = tmp_path / "commented.sh"
    script.write_text(
        "result=\"$(printf ok # )\nawk 'BEGIN { print 1 }'\n)\"; "
        "printf '%s\\n' \"$result\"\n",
        encoding="utf-8",
    )
    implementation = shell_implementation(script.name)
    job = select_job(repository_jobs, "filter-error-lines")
    runner = process_runner.ProcessRunner(corpus_root=tmp_path, awk_executable=None)
    call = functools.partial(skip_without_awk, job, implementation, runner)
    assert_missing_awk_policy(monkeypatch, call)
