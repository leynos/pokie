"""Refuse carriage returns that a multiline TOML string would hide.

`tomllib` normalizes CRLF to LF inside multiline strings, so such a return
never reaches the decoded value; this scan reads raw source before parsing.
"""

import re
import tomllib
import typing as typ

from job_corpus.ports import EvidenceFormatError

if typ.TYPE_CHECKING:
    import collections.abc as cabc
    import pathlib

_BARE_KEY = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-"
_SPACE = " \t\r\n"
_CONTENT_QUOTES = 2  # TOML lets 1-2 quotes before the delimiter be content.
_MESSAGE = "carriage returns need the 'hex' encoding"
_ENCODED_KEY = re.compile(r"\b(expected|divergences)\s*=")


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
        key = _names_content_key(document_text, start)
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


def _key_text_before(document_text: str, start: int) -> str | None:
    """Return the TOML key text immediately before an ``=`` at ``start``.

    Returns
    -------
    str | None
        The key token, including quotes when present, or ``None`` when the
        literal is not a value assigned after ``=``.
    """
    before = document_text[:start].rstrip(_SPACE)
    if not before.endswith("="):
        return None
    key = before[:-1].rstrip(_SPACE)
    if key.endswith(('"', "'")):
        return key[key.rfind(key[-1], 0, len(key) - 1) :]
    return key[len(key.rstrip(_BARE_KEY)) :]


def _decoded_key_name(key: str) -> str | None:
    """Return the final key component decoded from TOML key text.

    Returns
    -------
    str | None
        The leaf key name, or ``None`` when the key text does not parse.
    """
    try:
        document = tomllib.loads(f"{key} = 0")
    except tomllib.TOMLDecodeError:
        return None
    name = ""
    while isinstance(document, dict) and len(document) == 1:
        ((name, document),) = document.items()
    return name


def _stdout_content_key(document_text: str, start: int) -> str | None:
    """Return the divergence stdout key unless the context is expected output.

    Returns
    -------
    str | None
        ``alternatives.divergences.stdout`` outside an ``expected`` table, or
        ``None`` when the ``stdout`` key belongs to expected output.
    """
    contexts = list(_ENCODED_KEY.finditer(document_text[:start]))
    if contexts and contexts[-1].group(1) == "expected":
        return None
    return "alternatives.divergences.stdout"


def _names_content_key(document_text: str, start: int) -> str | None:
    """Return the encoded-content schema key the literal at ``start`` names.

    A quoted basic-string key decodes escapes, so an escaped letter names the
    key too. ``stdout`` is divergence content only when it is not expected
    output.

    Returns
    -------
    str | None
        ``cases.inputs.text``, ``alternatives.divergences.stdout``, or ``None``.
    """
    key = _key_text_before(document_text, start)
    if key is None:
        return None
    name = _decoded_key_name(key)
    if name == "text":
        return "cases.inputs.text"
    if name != "stdout":
        return None
    return _stdout_content_key(document_text, start)
