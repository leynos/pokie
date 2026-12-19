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

_DOLLAR_SPECIAL = re.compile(r"""[()'"\\`]""")
"""Characters that change the depth or quoting inside ``$(...)``."""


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


def _substitution_at(source: str, index: int) -> tuple[str, int] | None:
    """Return the command substitution starting at ``index``, if one does.

    Parameters
    ----------
    source : str
        The shell script's text.
    index : int
        The index to test.

    Returns
    -------
    tuple[str, int] | None
        The substitution's inner script and end index, or ``None``.
    """
    if source.startswith("$(", index):
        return _dollar_substitution(source, index)
    if source[index] == "`":
        return _backtick_substitution(source, index)
    return None


def _dollar_substitution(source: str, index: int) -> tuple[str, int]:
    """Return the body and end of the ``$(...)`` substitution at ``index``.

    Parameters
    ----------
    source : str
        The shell script's text.
    index : int
        The index of the opening ``$``.

    Returns
    -------
    tuple[str, int]
        The inner script text and the index just past its closing ``)``.
    """
    depth = 1
    cursor = index + 2
    start = cursor
    while depth:
        match = _DOLLAR_SPECIAL.search(source, cursor)
        if match is None:
            return source[start:], len(source)
        cursor = match.start()
        character = source[cursor]
        if character == "\\":
            cursor += 2
            continue
        if character in "'\"`":
            cursor = _quoted_end(source, cursor)
            continue
        if character == "(":
            depth += 1
        else:
            depth -= 1
            if depth == 0:
                return source[start:cursor], cursor + 1
        cursor += 1
    return source[start:], cursor


def _backtick_substitution(source: str, index: int) -> tuple[str, int]:
    """Return the body and end of the backtick substitution at ``index``.

    Parameters
    ----------
    source : str
        The shell script's text.
    index : int
        The index of the opening backtick.

    Returns
    -------
    tuple[str, int]
        The inner script text and the index just past its closing backtick.
    """
    end = _quoted_end(source, index)
    if end > index + 1 and source[end - 1] == "`":
        return source[index + 1 : end - 1], end
    return source[index + 1 :], end


def _double_quoted_scan(source: str, index: int) -> tuple[list[str], int]:
    """Collect substitutions in the double-quoted string at ``index``.

    Parameters
    ----------
    source : str
        The shell script's text.
    index : int
        The index of the opening double quote.

    Returns
    -------
    tuple[list[str], int]
        The inner scripts of substitutions inside the quotes, and the index
        just past the closing quote, or the end when unterminated.
    """
    nested: list[str] = []
    cursor = index + 1
    while cursor < len(source):
        character = source[cursor]
        if character == '"':
            return nested, cursor + 1
        found = _substitution_at(source, cursor)
        if found is not None:
            body, cursor = found
            nested.append(body)
            continue
        cursor += 2 if character == "\\" else 1
    return nested, cursor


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
    nested: list[str] = []
    index = 0
    at_word_start = True
    while index < len(source):
        character = source[index]
        if character == "\\":
            following = source[index + 1 : index + 2]
            at_word_start = following == "\n" and at_word_start
            index += 2
            continue
        if character == "'":
            index = _quoted_end(source, index)
            at_word_start = False
            continue
        if character == '"':
            inner, index = _double_quoted_scan(source, index)
            nested.extend(inner)
            at_word_start = False
            continue
        if _is_comment_start(character, at_word_start=at_word_start):
            newline = source.find("\n", index)
            index = len(source) if newline < 0 else newline
            continue
        found = _substitution_at(source, index)
        if found is not None:
            body, index = found
            nested.append(body)
            at_word_start = False
            continue
        at_word_start = _starts_word(character)
        index += 1
    yield from nested
