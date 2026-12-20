"""Parse the decision register and roadmap task identifiers.

These adapters read supplied Markdown text, so tests can exercise malformed
documents without touching the repository. A missing marker, unexpected
header, wrong row width, or unknown question is an `EvidenceFormatError`
carrying the document's corpus-relative path and offending key.
"""

import re
import typing as typ

from job_corpus import model
from job_corpus.ports import EvidenceFormatError

if typ.TYPE_CHECKING:
    import pathlib

START_MARKER = "<!-- decision-register:start -->"
"""The opening marker of the authoritative decision-register table."""

END_MARKER = "<!-- decision-register:end -->"
"""The closing marker of the authoritative decision-register table."""

_HEADER = (
    "ID",
    "Decision owner",
    "Evidence tasks",
    "Decide before",
    "Gates",
    "Corpus evidence",
    "Status",
)
"""The exact column order the register table must declare."""

_SEPARATOR = re.compile(r"^:?-+:?$")
_CELL_SPLIT = re.compile(r"(?<!\\)\|")
_ROADMAP_TASK = re.compile(r"^\s*[-*]\s+\[[ xX]\]\s+([0-9]+(?:\.[0-9]+)*)\.")


def _fail(relative: pathlib.PurePosixPath, key: str, message: str) -> typ.NoReturn:
    """Raise an `EvidenceFormatError` located at ``key`` in ``relative``.

    Parameters
    ----------
    relative : pathlib.PurePosixPath
        The corpus-relative document path.
    key : str
        The offending column, question, or table location.
    message : str
        The diagnostic without its location.

    Raises
    ------
    EvidenceFormatError
        Always, carrying ``relative`` and ``key``.
    """
    raise EvidenceFormatError(message, path=relative, key=key)


def _marked_block(markdown: str, relative: pathlib.PurePosixPath) -> tuple[str, ...]:
    """Return the lines between the two decision-register markers.

    Parameters
    ----------
    markdown : str
        The whole document text.
    relative : pathlib.PurePosixPath
        The document's path, used in a diagnostic.

    Returns
    -------
    tuple[str, ...]
        The lines strictly between the start and end markers.
    """
    lines = markdown.splitlines()
    starts = [index for index, line in enumerate(lines) if line.strip() == START_MARKER]
    ends = [index for index, line in enumerate(lines) if line.strip() == END_MARKER]
    if len(starts) != 1 or len(ends) != 1:
        _fail(relative, "", "register markers not found")
    start, end = starts[0], ends[0]
    if end <= start:
        _fail(relative, "", "register end marker precedes the start marker")
    return tuple(lines[start + 1 : end])


def split_table_cells(line: str) -> tuple[str, ...]:
    r"""Split one Markdown table row into trimmed cells.

    Parameters
    ----------
    line : str
        A row beginning and ending with ``|``.

    Returns
    -------
    tuple[str, ...]
        The cell texts without surrounding pipes or padding.

    Examples
    --------
    A pipe escaped by a backslash stays inside its cell::

        cells = split_table_cells(r"| a | b\|c |")
        assert cells == ("a", r"b\|c")
    """
    body = line.strip().removeprefix("|")
    if body.endswith("|") and not body.endswith(r"\|"):
        body = body.removesuffix("|")
    return tuple(cell.strip() for cell in _CELL_SPLIT.split(body))


def _table_rows(
    lines: tuple[str, ...], relative: pathlib.PurePosixPath
) -> list[tuple[str, ...]]:
    """Return non-separator table rows after validating the header.

    Parameters
    ----------
    lines : tuple[str, ...]
        The marked block's lines.
    relative : pathlib.PurePosixPath
        The document's path, used in diagnostics.

    Returns
    -------
    list[tuple[str, ...]]
        Data rows in document order.
    """
    rows = [
        split_table_cells(line)
        for line in lines
        if line.strip().startswith("|")
        and not all(_SEPARATOR.match(cell) for cell in split_table_cells(line))
    ]
    if not rows or rows[0] != _HEADER:
        _fail(relative, "header", "unexpected register table header")
    return rows[1:]


def _tokens(cell: str) -> tuple[str, ...]:
    """Split a comma-separated cell into stripped, unquoted tokens.

    Parameters
    ----------
    cell : str
        The raw cell text.

    Returns
    -------
    tuple[str, ...]
        Non-empty tokens; wrapping backticks are removed.
    """
    cleaned = cell.replace("`", "")
    return tuple(token.strip() for token in cleaned.split(",") if token.strip())


def _entry(
    cells: tuple[str, ...], relative: pathlib.PurePosixPath
) -> model.RegisterEntry:
    """Build one register entry from a validated-width table row.

    Parameters
    ----------
    cells : tuple[str, ...]
        The row's seven cells in header order.
    relative : pathlib.PurePosixPath
        The document's path, used in diagnostics.

    Returns
    -------
    model.RegisterEntry
        The parsed row.
    """
    identifier = cells[0] if cells else "row"
    if len(cells) != len(_HEADER):
        message = f"expected {len(_HEADER)} cells; found {len(cells)}"
        _fail(relative, identifier, message)
    try:
        question = model.QuestionId(identifier.replace("`", "").strip())
    except ValueError:
        _fail(relative, identifier, f"unknown question {identifier!r}")
    if not cells[6].strip():
        _fail(relative, identifier, "status is empty")
    deadline = _tokens(cells[3])
    if len(deadline) != 1:
        _fail(
            relative,
            identifier,
            f"decide-before must name one task; found {len(deadline)}",
        )
    return model.RegisterEntry(
        question=question,
        owner=cells[1],
        evidence_tasks=_tokens(cells[2]),
        decide_before=deadline[0],
        gates=_tokens(cells[4]),
        corpus_evidence=_tokens(cells[5]),
    )


def load_register(
    markdown: str, relative: pathlib.PurePosixPath
) -> tuple[model.RegisterEntry, ...]:
    """Parse the decision-register table from a Markdown document.

    Parameters
    ----------
    markdown : str
        The full document text, including the register markers.
    relative : pathlib.PurePosixPath
        The document's corpus-relative path, used in diagnostics.

    Returns
    -------
    tuple[model.RegisterEntry, ...]
        One entry per table row, in document order.

    Examples
    --------
    >>> import pathlib
    >>> load_register("# no table", pathlib.PurePosixPath("register.md"))
    Traceback (most recent call last):
        ...
    job_corpus.ports.EvidenceFormatError: register.md: : register markers not found
    """
    block = _marked_block(markdown, relative)
    return tuple(_entry(cells, relative) for cells in _table_rows(block, relative))


def load_roadmap_task_ids(
    markdown: str, relative: pathlib.PurePosixPath
) -> tuple[str, ...]:
    r"""Extract roadmap task identifiers in document order.

    Parameters
    ----------
    markdown : str
        The roadmap document text.
    relative : pathlib.PurePosixPath
        The roadmap's repository-relative path, used in diagnostics.

    Returns
    -------
    tuple[str, ...]
        Task identifiers such as ``1.1.1`` and ``4.1.2``, without the trailing
        full stop.

    Examples
    --------
    >>> import pathlib
    >>> roadmap = "- [ ] 1.1.1. First task.\\n"
    >>> load_roadmap_task_ids(roadmap, pathlib.PurePosixPath("roadmap.md"))
    ('1.1.1',)
    """
    tasks: list[str] = []
    for line in markdown.splitlines():
        match = _ROADMAP_TASK.match(line)
        if match is None:
            continue
        task = match.group(1)
        if task in tasks:
            _fail(relative, task, f"duplicate roadmap task {task!r}")
        tasks.append(task)
    return tuple(tasks)
