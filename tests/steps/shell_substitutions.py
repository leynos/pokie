"""Extract command substitutions from shell scripts.

`shlex` treats a double-quoted command substitution as one word, hiding the
commands inside it. This module scans the raw shell text for ``$(...)`` and
backtick substitutions, including those within double quotes, so callers can
inspect their bodies as shell scripts in their own right.
"""

import re
import typing as typ

if typ.TYPE_CHECKING:
    import collections.abc as cabc

_WORD_BOUNDARY_CHARACTERS = frozenset(" \t\r;&|()<>")
"""Characters after which a new shell word begins."""

_SUBSTITUTION_PLACEHOLDER = "__command_substitution__"
"""Word substituted for a command substitution during outer tokenization."""

_DOLLAR_TOKEN = re.compile(
    r"""
    (?P<open>\()
    |(?P<close>\))
    |(?P<comment>(?<![^ \t\r\n;&|()<>])\#[^\n]*)
    |(?P<quoted>'(?:[^']*)'?|"(?:\\.|[^"\\])*"?|`(?:\\.|[^`\\])*`?)
    |(?P<escape>\\.)
    """,
    re.VERBOSE | re.DOTALL,
)
"""Shell tokens that affect the structure of a ``$(...)`` substitution."""


def _quoted_end(source: str, index: int) -> int:
    """Return the index just past the quoted fragment opening at ``index``.

    Single quotes take no escapes; double quotes and backticks do.

    Parameters
    ----------
    source : str
        The shell script's text.
    index : int
        The index of the opening quote or backtick.

    Returns
    -------
    int
        The index just past the closing delimiter, or the text's end when
        unterminated.
    """
    delimiter = source[index]
    escaped = delimiter != "'"
    cursor = index + 1
    while cursor < len(source):
        character = source[cursor]
        if character == "\\" and escaped:
            cursor += 2
            continue
        cursor += 1
        if character == delimiter:
            break
    return cursor


def _substitution_at(source: str, index: int) -> tuple[str, int, bool] | None:
    """Return the command substitution starting at ``index``, if one does.

    Parameters
    ----------
    source : str
        The shell script's text.
    index : int
        The index to test.

    Returns
    -------
    tuple[str, int, bool] | None
        The substitution's inner script, end index, and whether it was
        terminated, or ``None`` when no substitution starts at ``index``.
    """
    if source.startswith("$(", index):
        return _closed_body(source, index + 2, _dollar_end(source, index + 2))
    if source[index] == "`":
        return _closed_body(source, index + 1, _backtick_end(source, index))
    return None


def _closed_body(source: str, start: int, closing: int | None) -> tuple[str, int, bool]:
    """Return a substitution's body and end index from its closing offset.

    Parameters
    ----------
    source : str
        The shell script's text.
    start : int
        The first index of the substitution body.
    closing : int | None
        The closing delimiter's index, or ``None`` when unterminated.

    Returns
    -------
    tuple[str, int, bool]
        The inner script text, the index just past the substitution, and
        whether the closing delimiter was present.
    """
    if closing is None:
        return source[start:], len(source), False
    return source[start:closing], closing + 1, True


def _depth_delta(lastgroup: str | None) -> int:
    """Return the nesting change for a ``$(...)`` token kind.

    Returns
    -------
    int
        ``1`` for an opening parenthesis, ``-1`` for a closing one, else ``0``.
    """
    if lastgroup == "open":
        return 1
    if lastgroup == "close":
        return -1
    return 0


def _dollar_end(source: str, start: int) -> int | None:
    """Return the closing ``)`` offset of a ``$(...)`` body, if it closes.

    Parameters
    ----------
    source : str
        The shell script's text.
    start : int
        The first index of the substitution body.

    Returns
    -------
    int | None
        The offset of the matching ``)``, or ``None`` when unterminated.
    """
    depth = 1
    for token in _DOLLAR_TOKEN.finditer(source, start):
        depth += _depth_delta(token.lastgroup)
        if depth == 0:
            return token.start()
    return None


def _backtick_end(source: str, index: int) -> int | None:
    """Return the closing backtick offset of the substitution at ``index``.

    Parameters
    ----------
    source : str
        The shell script's text.
    index : int
        The index of the opening backtick.

    Returns
    -------
    int | None
        The closing backtick's index, or ``None`` when unterminated.
    """
    end = _quoted_end(source, index)
    if end > index + 1 and source[end - 1] == "`":
        return end - 1
    return None


def _double_quoted_piece(source: str, index: int) -> tuple[str, list[str], int, bool]:
    """Return a masked double-quoted fragment and the substitutions inside it.

    Parameters
    ----------
    source : str
        The shell script's text.
    index : int
        The index of the opening double quote.

    Returns
    -------
    tuple[str, list[str], int, bool]
        The double-quoted fragment with substitutions replaced by a
        placeholder, the inner scripts of those substitutions, the index just
        past the closing quote (or the end when unterminated), and whether the
        quote closed.
    """
    pieces = ['"']
    nested: list[str] = []
    complete = True
    cursor = index + 1
    while cursor < len(source):
        character = source[cursor]
        if character == '"':
            pieces.append('"')
            return "".join(pieces), nested, cursor + 1, complete
        found = _substitution_at(source, cursor)
        if found is not None:
            body, cursor, closed = found
            nested.append(body)
            complete &= closed
            pieces.append(_SUBSTITUTION_PLACEHOLDER)
            continue
        if character == "\\":
            pieces.append(source[cursor : cursor + 2])
            cursor += 2
            continue
        pieces.append(character)
        cursor += 1
    return "".join(pieces), nested, cursor, False


def _is_comment_start(character: str, *, at_word_start: bool) -> bool:
    """Return whether ``character`` opens a shell comment at a word start.

    Returns
    -------
    bool
    """
    return character == "#" and at_word_start


def _starts_word(character: str) -> bool:
    """Return whether ``character`` begins a new shell word or line.

    Returns
    -------
    bool
    """
    return character == "\n" or character in _WORD_BOUNDARY_CHARACTERS


def line_end(source: str, index: int) -> int:
    """Return the index of the newline ending the comment at ``index``.

    Parameters
    ----------
    source : str
        The shell script's text.
    index : int
        The index of the leading ``#``.

    Returns
    -------
    int
        The newline's index, or the text's end when no newline follows.
    """
    newline = source.find("\n", index)
    return len(source) if newline < 0 else newline


def _escape_preserves_word(following: str, *, at_word_start: bool) -> bool:
    """Return whether a backslash-newline keeps a word-start state.

    Returns
    -------
    bool
    """
    return at_word_start if following == "\n" else False


def _append_double_quoted(
    source: str, index: int, masked: list[str], nested: list[str]
) -> tuple[int, bool]:
    """Append a masked double-quoted fragment and collect its substitutions.

    Returns
    -------
    tuple[int, bool]
        The index after the fragment and whether the fragment closed.
    """
    piece, inner, end, complete = _double_quoted_piece(source, index)
    masked.append(piece)
    nested.extend(inner)
    return end, complete


def _append_substitution(
    found: tuple[str, int, bool], masked: list[str], nested: list[str]
) -> tuple[int, bool]:
    """Append a placeholder and collect the body of a found substitution.

    Returns
    -------
    tuple[int, bool]
        The index just past the substitution and whether it closed.
    """
    body, end, closed = found
    nested.append(body)
    masked.append(_SUBSTITUTION_PLACEHOLDER)
    return end, closed


def _append_escaped_or_single(
    source: str, index: int, masked: list[str], *, at_word_start: bool
) -> tuple[int, bool]:
    """Append a backslash escape or single-quoted fragment to masked text.

    Returns
    -------
    tuple[int, bool]
        The index just past the appended text and the resulting word-start
        state.
    """
    if source[index] == "\\":
        masked.append(source[index : index + 2])
        return index + 2, _escape_preserves_word(
            source[index + 1 : index + 2], at_word_start=at_word_start
        )
    end = _quoted_end(source, index)
    masked.append(source[index:end])
    return end, False


def _scan_substitutions(source: str) -> tuple[str, list[str], bool]:
    """Return masked shell text, substitution bodies, and completeness.

    Parameters
    ----------
    source : str
        The shell script's text.

    Returns
    -------
    tuple[str, list[str], bool]
        The text with each command substitution replaced by a placeholder
        word, the inner script of each substitution, and whether every
        substitution and double-quoted fragment closed.
    """
    masked: list[str] = []
    nested: list[str] = []
    complete = True
    index = 0
    at_word_start = True
    while index < len(source):
        character = source[index]
        if character in "\\'":
            index, at_word_start = _append_escaped_or_single(
                source, index, masked, at_word_start=at_word_start
            )
            continue
        if character == '"':
            index, piece_complete = _append_double_quoted(source, index, masked, nested)
            complete &= piece_complete
            at_word_start = False
            continue
        if _is_comment_start(character, at_word_start=at_word_start):
            end = line_end(source, index)
            masked.append(source[index:end])
            index = end
            continue
        found = _substitution_at(source, index)
        if found is not None:
            index, closed = _append_substitution(found, masked, nested)
            complete &= closed
            at_word_start = False
            continue
        masked.append(character)
        at_word_start = _starts_word(character)
        index += 1
    return "".join(masked), nested, complete


def nested_substitutions(source: str) -> cabc.Iterator[str]:
    """Yield the script text of each command substitution in a shell script.

    Substitutions inside double quotes are included; single-quoted text,
    comments, and escapes are skipped.

    Parameters
    ----------
    source : str
        The shell script's text.

    Yields
    ------
    str
        The inner script of each ``$(...)`` or backtick substitution.
    """
    _, nested, _ = _scan_substitutions(source)
    yield from nested


def mask_substitutions(source: str) -> tuple[str, bool]:
    """Replace command substitutions with a placeholder shell word.

    Replacing a substitution before outer tokenization keeps an independently
    quoted substitution body from breaking the outer lexer, while retaining
    the surrounding command positions.

    Parameters
    ----------
    source : str
        The shell script's text.

    Returns
    -------
    tuple[str, bool]
        The masked script text and whether every substitution and
        double-quoted fragment closed.

    Examples
    --------
    >>> mask_substitutions('echo "$(printf ok)"')
    ('echo "__command_substitution__"', True)
    """
    masked, _, complete = _scan_substitutions(source)
    return masked, complete
