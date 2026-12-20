"""Refuse carriage returns that a multiline TOML string would hide.

`tomllib` normalizes CRLF to LF inside multiline strings, so such a return
never reaches the decoded value; this scan reads raw source before parsing.
"""

import tomllib
import typing as typ

from job_corpus.ports import EvidenceFormatError

if typ.TYPE_CHECKING:
    import collections.abc as cabc
    import pathlib

_CONTENT_QUOTES = 2  # TOML lets 1-2 quotes before the delimiter be content.
_MESSAGE = "carriage returns need the 'hex' encoding"
_MARKER = "__pokie_carriage_return_probe__"


def reject_multiline_text_carriage_returns(
    document_text: str, relative: pathlib.PurePosixPath
) -> None:
    r'''Refuse encoded content whose multiline string holds a carriage return.

    Scanning the raw source is the point: parsing is what normalizes the
    carriage return away. ``text`` occurs under ``cases.inputs`` and ``stdout``
    under divergence tables.

    Raises
    ------
    EvidenceFormatError
        If a multiline string assigned to ``text`` or divergence ``stdout``
        contains a carriage return.

    Examples
    --------
    ``'inputs = [{ text = """a\r\nb""" }]'`` raises, naming
    ``cases.inputs.text``; a divergence ``stdout`` raises, naming
    ``alternatives.divergences.stdout``.
    '''
    for start, end in _multiline_spans(document_text):
        if "\r" not in document_text[start:end]:
            continue
        key = _names_content_key(document_text, start, end)
        if key is not None:
            raise EvidenceFormatError(_MESSAGE, path=relative, key=key)


def _multiline_spans(document_text: str) -> cabc.Iterator[tuple[int, int]]:
    """Yield each multiline string's bounds, skipping comments and plain strings.

    Yields
    ------
    tuple[int, int]
        The start and end offsets of one multiline string's raw source.
    """
    index = 0
    while index < len(document_text):
        character = document_text[index]
        if character == "#":
            newline = document_text.find("\n", index)
            index = len(document_text) if newline < 0 else newline + 1
            continue
        if character not in "\"'":
            index += 1
            continue
        end = _literal_end(document_text, index)
        if document_text.startswith(character * 3, index):
            yield index, end
        index = end


def _literal_end(document_text: str, start: int) -> int:
    """Return the index just past the literal opening at ``start``.

    Basic strings honour backslash escapes and literals have none; an
    unterminated literal ends at the document's end, for `tomllib` to report.

    Returns
    -------
    int
        The offset just past the literal, or where scanning stopped.
    """
    quote = document_text[start]
    multiline = document_text.startswith(quote * 3, start)
    delimiter = quote * 3 if multiline else quote
    index = start + len(delimiter)
    while index < len(document_text):
        character = document_text[index]
        if character == "\\" and quote == '"':
            index += 2
            continue
        if character == "\n" and not multiline:
            return index
        if document_text.startswith(delimiter, index):
            return _closing_end(document_text, index) if multiline else index + 1
        index += 1
    return index


def _closing_end(document_text: str, start: int) -> int:
    """Return the index just past a closing delimiter and its content quotes.

    Returns
    -------
    int
    """
    quote = document_text[start]
    end = start + 3
    extra = document_text[end : end + _CONTENT_QUOTES]
    return end + len(extra) - len(extra.lstrip(quote))


def _unused_marker(document_text: str) -> str:
    """Return a probe marker absent from ``document_text``.

    Returns
    -------
    str
        A TOML-safe marker that identifies the replaced literal uniquely.
    """
    marker = _MARKER
    while marker in document_text:
        marker += "_"
    return marker


def _marker_paths(document: object, marker: str) -> tuple[tuple[str, ...], ...]:
    """Return every dictionary-key path whose string value equals ``marker``.

    Returns
    -------
    tuple[tuple[str, ...], ...]
        The key paths, without list indices, in traversal order.
    """
    paths: list[tuple[str, ...]] = []
    stack: list[tuple[object, tuple[str, ...]]] = [(document, ())]
    while stack:
        value, path = stack.pop()
        match value:
            case str():
                if value == marker:
                    paths.append(path)
            case dict():
                stack.extend((item, (*path, str(key))) for key, item in value.items())
            case list():
                stack.extend((item, path) for item in value)
    return tuple(paths)


def _schema_key(path: tuple[str, ...]) -> str | None:
    """Return the encoded-content schema key for a parsed value's path.

    Returns
    -------
    str | None
        ``cases.inputs.text``, ``alternatives.divergences.stdout``, or ``None``.
    """
    if not path:
        return None
    if path[-1] == "text":
        return "cases.inputs.text"
    if path[-1] == "stdout" and "expected" not in path[:-1]:
        return "alternatives.divergences.stdout"
    return None


def _probe_marker_paths(
    document_text: str, start: int, end: int, marker: str
) -> tuple[tuple[str, ...], ...]:
    """Return the paths of a probe whose literal at ``start`` is the marker.

    Returns
    -------
    tuple[tuple[str, ...], ...]
        The matching paths, or an empty tuple when the probe does not parse.
    """
    probe = f'{document_text[:start]}"{marker}"{document_text[end:]}'
    try:
        document = tomllib.loads(probe)
    except tomllib.TOMLDecodeError:
        return ()
    return _marker_paths(document, marker)


def _names_content_key(document_text: str, start: int, end: int) -> str | None:
    """Return the encoded-content schema key the literal at ``start`` names.

    Parsing a probe document with the literal replaced by a marker resolves
    its TOML path without mistaking strings or comments for schema keys.

    Returns
    -------
    str | None
        ``cases.inputs.text``, ``alternatives.divergences.stdout``, or ``None``.
    """
    marker = _unused_marker(document_text)
    while True:
        paths = _probe_marker_paths(document_text, start, end, marker)
        if len(paths) == 1:
            return _schema_key(paths[0])
        if not paths:
            return None
        # Another decoded string spells the marker via escapes, so widen it.
        marker += "_"
