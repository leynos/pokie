"""Inspect shell scripts for awk invocations at command positions.

The shared missing-awk guard reads a shell script as text. It splits unquoted
newlines into explicit command separators first, because `shlex` discards
linefeeds as whitespace and would otherwise treat a command on the next line
as an argument to the previous one. Command substitutions inside double quotes
hide their own command positions from `shlex`, so their bodies are inspected
as shell scripts in turn.
"""

import enum
import shlex
import typing as typ

from steps.shell_substitutions import (
    line_end,
    mask_substitutions,
    nested_substitutions,
)

if typ.TYPE_CHECKING:
    import collections.abc as cabc
    import pathlib

_AWK_COMMAND_NAMES = frozenset({"awk", "gawk", "mawk"})
"""Command names whose presence makes a shell script depend on awk."""

_READ_FAILURES = (OSError, UnicodeDecodeError)
"""What reading a shell script raises, named for the lint parser."""

_LEX_FAILURES = (ValueError,)
"""What lexing a shell script raises, named for the lint parser."""


class AwkInspection(enum.Enum):
    """How inspection classified a shell script's awk dependency."""

    REQUIRED = "required"
    """The script invokes awk at a command position."""

    NOT_REQUIRED = "not-required"
    """Every inspected fragment tokenized without an awk command."""

    UNINSPECTABLE = "uninspectable"
    """The script could not be read or tokenized, so its need is unknown."""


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

_WORD_BOUNDARY_CHARACTERS = frozenset(" \t\r;&|()<>")
"""Characters after which a new shell word begins."""


def _is_double_quote_escape(quote: str, source: str, index: int) -> bool:
    """Return whether a backslash inside a quoted fragment escapes a character.

    Parameters
    ----------
    quote : str
        The opening quote character.
    source : str
        The shell script's text.
    index : int
        The index of the backslash.

    Returns
    -------
    bool
        ``True`` when the backslash escapes characters inside double quotes.
    """
    if quote != '"' or source[index] != "\\":
        return False
    return index + 1 < len(source)


def _quoted_fragment(source: str, index: int) -> tuple[str, int]:
    """Return one quoted shell fragment and the index just past it.

    Parameters
    ----------
    source : str
        The shell script's text.
    index : int
        The index of the opening quote.

    Returns
    -------
    tuple[str, int]
        The fragment, including its quotes, and the index after it.
    """
    quote = source[index]
    pieces = [quote]
    index += 1
    while index < len(source):
        character = source[index]
        if _is_double_quote_escape(quote, source, index):
            following = source[index + 1]
            if following != "\n":
                pieces.append(source[index : index + 2])
            index += 2
            continue
        pieces.append(character)
        index += 1
        if character == quote:
            break
    return "".join(pieces), index


def _consume_escape(
    source: str, index: int, *, at_word_start: bool
) -> tuple[str, int, bool]:
    """Return one backslash escape, its end index, and word-start state.

    Parameters
    ----------
    source : str
        The shell script's text.
    index : int
        The index of the backslash.
    at_word_start : bool
        Whether the escape begins at a word boundary.

    Returns
    -------
    tuple[str, int, bool]
        The escaped pair, or an empty string for a backslash-newline
        continuation, the index after the consumed characters, and whether
        the following character starts a word.
    """
    if index + 1 >= len(source):
        return source[index], index + 1, False
    following = source[index + 1]
    if following == "\n":
        return "", index + 2, at_word_start
    return source[index : index + 2], index + 2, False


def _separate_newlines(source: str) -> str:
    """Replace unquoted command-terminating newlines with separators.

    Quoted newlines, backslash continuations, and comments keep their shell
    meaning: quoted newlines stay content, a backslash-newline joins lines,
    and a comment ends at the separator that replaces its newline.

    Parameters
    ----------
    source : str
        The shell script's text.

    Returns
    -------
    str
        The text with each unquoted, unescaped newline replaced by `` ; ``,
        so `shlex` emits a command separator token instead of dropping it.
    """
    pieces: list[str] = []
    index = 0
    at_word_start = True
    while index < len(source):
        character = source[index]
        if character in "'\"":
            fragment, index = _quoted_fragment(source, index)
            pieces.append(fragment)
            at_word_start = False
            continue
        if character == "\\":
            escape, index, at_word_start = _consume_escape(
                source, index, at_word_start=at_word_start
            )
            pieces.append(escape)
            continue
        if character == "#" and at_word_start:
            index = line_end(source, index)
            continue
        if character == "\n":
            pieces.append(" ; ")
            at_word_start = True
            index += 1
            continue
        pieces.append(character)
        at_word_start = character in _WORD_BOUNDARY_CHARACTERS
        index += 1
    return "".join(pieces)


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
        if token in _SHELL_COMMAND_SEPARATORS:
            expect_command = True
            continue
        if _is_environment_assignment(token):
            continue
        if not expect_command:
            continue
        if token in _SHELL_COMMAND_KEYWORDS:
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
    if command in {"$JOB_CORPUS_AWK", "$AWK"}:
        return "awk"
    if command.startswith("${") and command.endswith("}"):
        variable, separator, default = command[2:-1].partition(":-")
        if separator:
            return default.rsplit("/", 1)[-1]
        return "awk" if variable in {"JOB_CORPUS_AWK", "AWK"} else command
    return command.rsplit("/", 1)[-1]


def _tokens(source: str) -> list[str]:
    """Lex one shell script into words and operator tokens.

    Parameters
    ----------
    source : str
        The shell script's text.

    Returns
    -------
    list[str]
        The tokens `shlex` produces after separating newlines.
    """
    lexer = shlex.shlex(
        _separate_newlines(source), posix=True, punctuation_chars="();<>|&"
    )
    lexer.whitespace_split = True
    lexer.commenters = ""
    return list(lexer)


def _masked_tokens(source: str) -> list[str] | None:
    """Mask command substitutions and tokenize a shell fragment.

    Returns
    -------
    list[str] | None
        The fragment's tokens, or ``None`` when the fragment is incomplete
        or fails tokenization.
    """
    masked, is_complete = mask_substitutions(source)
    if not is_complete:
        return None
    try:
        return _tokens(masked)
    except _LEX_FAILURES:
        return None


def _source_invokes_awk(source: str) -> AwkInspection:
    """Classify whether any shell text invokes awk, including substitutions.

    A fragment that fails tokenization is reported as ``UNINSPECTABLE`` when
    no other fragment establishes an awk dependency.

    Parameters
    ----------
    source : str
        The shell script's text.

    Returns
    -------
    AwkInspection
        ``REQUIRED`` when a command word, directly or nested, names awk;
        ``NOT_REQUIRED`` when every fragment tokenizes without awk; or
        ``UNINSPECTABLE`` when a fragment fails tokenization and no fragment
        shows an awk invocation.
    """
    pending = [source]
    uninspectable = False
    while pending:
        current = pending.pop()
        pending.extend(nested_substitutions(current))
        tokens = _masked_tokens(current)
        if tokens is None:
            uninspectable = True
            continue
        if any(
            _awk_command(command) in _AWK_COMMAND_NAMES
            for command in _shell_commands(tokens)
        ):
            return AwkInspection.REQUIRED
    if uninspectable:
        return AwkInspection.UNINSPECTABLE
    return AwkInspection.NOT_REQUIRED


def script_invokes_awk(script: pathlib.Path) -> AwkInspection:
    """Return whether a shell script runs awk at a command position.

    Parameters
    ----------
    script : pathlib.Path
        The shell script to inspect.

    Returns
    -------
    AwkInspection
        ``REQUIRED`` when a command word, including inside a command
        substitution, invokes awk; ``NOT_REQUIRED`` when it does not; or
        ``UNINSPECTABLE`` when the script cannot be read or tokenized.
    """
    try:
        source = script.read_text(encoding="utf-8")
    except _READ_FAILURES:
        return AwkInspection.UNINSPECTABLE
    return _source_invokes_awk(source)
