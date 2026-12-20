"""Unit tests for the shell command-substitution scanner.

The scanner extracts ``$(...)`` and backtick substitutions from raw shell text
so the missing-awk guard can inspect commands hidden inside double quotes.
"""

import hypothesis as hyp
import pytest
from hypothesis import strategies as st
from steps.shell_substitutions import mask_substitutions, nested_substitutions


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        pytest.param(
            "echo \"$(awk '{print}')\"\n",
            ["awk '{print}'"],
            id="double-quoted-dollar",
        ),
        pytest.param(
            "x=$(one); y=`two`\n",
            ["one", "two"],
            id="unquoted-dollar-and-backtick",
        ),
        pytest.param(
            'echo "$(printf "%s" "a)b")"\n',
            ['printf "%s" "a)b"'],
            id="quoted-parenthesis-inside-substitution",
        ),
        pytest.param(
            'echo "$(echo (nested))"\n',
            ["echo (nested)"],
            id="nested-parentheses-in-substitution",
        ),
        pytest.param(
            'echo "$(echo `echo hi`)"\n',
            ["echo `echo hi`"],
            id="backtick-inside-substitution",
        ),
        pytest.param(
            'echo "$(a\\)b)"\n',
            ["a\\)b"],
            id="escaped-parenthesis",
        ),
        pytest.param(
            'echo "$(echo "a\\"b")"\n',
            ['echo "a\\"b"'],
            id="escaped-quote-in-substitution",
        ),
        pytest.param(
            "echo \"$(echo 'a)b')\"\n",
            ["echo 'a)b'"],
            id="single-quoted-parenthesis",
        ),
        pytest.param(
            'echo "$(echo `printf ")"`)"\n',
            ['echo `printf ")"`'],
            id="backtick-quoted-parenthesis",
        ),
        pytest.param(
            'echo "$(awk\n',
            ["awk\n"],
            id="unterminated-dollar",
        ),
        pytest.param(
            'echo "`awk\n',
            ["awk\n"],
            id="unterminated-backtick",
        ),
        pytest.param(
            "echo \"$(echo 'unterminated)\n",
            ["echo 'unterminated)\n"],
            id="unterminated-single-quote-in-substitution",
        ),
        pytest.param("echo '$(awk)'\n", [], id="single-quoted-literal"),
        pytest.param("# $(awk)\necho ok\n", [], id="comment"),
        pytest.param('echo "abc\\', [], id="unterminated-double-quote-backslash"),
        pytest.param("echo 'unterminated", [], id="unterminated-single-quote"),
        pytest.param("echo \\$(awk)\n", [], id="escaped-dollar"),
        pytest.param('echo x"$(inner)"\n', ["inner"], id="mid-word-quote"),
        pytest.param("echo a\\\n$(awk)\n", ["awk"], id="escaped-newline"),
        pytest.param(
            "echo x#$(awk '{print}')\n",
            ["awk '{print}'"],
            id="hash-after-word",
        ),
        pytest.param(
            "result=\"$(printf ok # )\nawk 'BEGIN { print 1 }'\n)\"; "
            "printf '%s\\n' \"$result\"\n",
            ["printf ok # )\nawk 'BEGIN { print 1 }'\n"],
            id="comment-inside-substitution",
        ),
        pytest.param(
            'echo "$(foo#bar)"\n',
            ["foo#bar"],
            id="literal-hash-in-word",
        ),
    ],
)
def test_nested_substitutions_recovers_inner_scripts(
    source: str, expected: list[str]
) -> None:
    """The scanner yields each substitution body, including quoted ones."""
    observed = list(nested_substitutions(source))
    why = f"nested_substitutions({source!r}) must yield {expected!r}; got {observed!r}"
    assert observed == expected, why


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        pytest.param(
            'result="$(printf \'%s\' "can\'t")"; echo done\n',
            'result="__command_substitution__"; echo done\n',
            id="independently-quoted-double-quoted-substitution",
        ),
        pytest.param(
            "x=$(one); y=`two`\n",
            "x=__command_substitution__; y=__command_substitution__\n",
            id="unquoted-dollar-and-backtick",
        ),
        pytest.param(
            "echo '$(awk)'\n",
            "echo '$(awk)'\n",
            id="single-quoted-literal",
        ),
    ],
)
def test_mask_substitutions_replaces_command_substitutions(
    source: str, expected: str
) -> None:
    """Masking removes nested quoting while preserving outer command positions."""
    masked, complete = mask_substitutions(source)
    why = f"mask_substitutions({source!r}) must produce {expected!r}; got {masked!r}"
    assert masked == expected, why
    assert complete is True, why


@pytest.mark.parametrize(
    "source",
    [
        pytest.param("echo $(printf ok\n", id="unterminated-dollar"),
        pytest.param("echo `printf ok\n", id="unterminated-backtick"),
        pytest.param('echo "unterminated\n', id="unterminated-double-quote"),
    ],
)
def test_mask_substitutions_reports_incomplete_shell(source: str) -> None:
    """Unterminated substitutions and quotes are reported as incomplete."""
    masked, complete = mask_substitutions(source)
    why = f"mask_substitutions({source!r}) must be incomplete; got {masked!r}"
    assert complete is False, why


@hyp.given(source=st.text())
@hyp.example(source="echo \"$(awk '{print}')\"\n")
@hyp.example(source='result="$(printf \'%s\' "can\'t")"; echo done\n')
def test_substitution_scanner_accepts_arbitrary_text(source: str) -> None:
    """The scanner and masker accept arbitrary text without raising."""
    masked, complete = mask_substitutions(source)
    nested = list(nested_substitutions(source))
    why = f"masking {source!r} returned {masked!r} and nested {nested!r}"
    assert isinstance(masked, str), why
    assert isinstance(complete, bool), why


@hyp.given(source=st.text())
@hyp.example(source="echo \"$(awk '{print}')\"\n")
@hyp.example(source='echo "$(printf \'%s\' "can\'t")"\n')
def test_complete_masking_leaves_no_substitutions(source: str) -> None:
    """Complete masking leaves no substitution opener for the outer lexer."""
    masked, complete = mask_substitutions(source)
    if not complete:
        return
    remaining = list(nested_substitutions(masked))
    why = f"masked {source!r} as {masked!r}, which still yields {remaining!r}"
    assert not remaining, why


@hyp.given(source=st.text())
@hyp.example(source="echo ok\n")
@hyp.example(source="echo 'literal'\n")
def test_masking_preserves_text_without_substitutions_or_quotes(source: str) -> None:
    """Text with no substitution opener, backtick, or double quote is unchanged."""
    hyp.assume(not any(marker in source for marker in ("$(", "`", '"')))
    masked, complete = mask_substitutions(source)
    why = f"plain text {source!r} must pass through unchanged"
    assert (masked, complete) == (source, True), why
    plain_nested = list(nested_substitutions(source))
    assert not plain_nested, why
