"""Trace repository documents and declarations into resolvable identifiers.

This adapter reads Markdown documents, the roadmap, and test modules, and
returns the anchor, task, and pytest node identifiers that evidence references
resolve against.
"""

import ast
import pathlib
import re
import typing as typ

from job_corpus.ports import EvidenceFormatError

if typ.TYPE_CHECKING:  # pragma: no cover - type-checking imports only.
    import collections.abc as cabc

    from contract_ratification import model

_HEADING = re.compile(r"^#{1,6}\s+(.*?)\s*#*\s*$")
_FOOTNOTE = re.compile(r"^\[\^([^\]]+)\]:")
_TASK = re.compile(r"^\s*[-*]\s+\[[ xX]\]\s+([0-9]+(?:\.[0-9]+)*)\.")
_FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
_NON_SLUG = re.compile(r"[^\w\s-]", re.UNICODE)


def heading_slug(text: str) -> str:
    """Return the GitHub-style anchor slug of one heading's text.

    Parameters
    ----------
    text : str
        Heading text without the leading hashes.

    Returns
    -------
    str
        Lowercase slug with punctuation removed and spaces as hyphens.

    Examples
    --------
    >>> heading_slug("4.1. Input and fields")
    '41-input-and-fields'
    """
    lowered = text.strip().lower()
    return _NON_SLUG.sub("", lowered).replace(" ", "-")


def _closes_fence(line: str, marker: str, fence: str, fence_length: int) -> bool:
    """Return whether one delimiter line closes the active fence.

    Returns
    -------
    bool
    """
    if marker[0] != fence:
        return False
    if len(marker) < fence_length:
        return False
    return line.strip() == marker


def _update_fence(line: str, fence: str, fence_length: int) -> tuple[str, int, bool]:
    """Return the fence state after one line and whether to skip it.

    Returns
    -------
    tuple[str, int, bool]
        The delimiter character, its run length, and whether the line is
        inside or opens or closes a fence.
    """
    delimiter = _FENCE.match(line)
    if delimiter is None:
        return fence, fence_length, bool(fence)
    marker = delimiter.group(1)
    if not fence:
        return marker[0], len(marker), True
    if _closes_fence(line, marker, fence, fence_length):
        return "", 0, True
    return fence, fence_length, True


def _allocate_anchor(found: set[str], base: str) -> str:
    """Return the first unused GitHub-style slug for a heading.

    Returns
    -------
    str
    """
    slug = base
    suffix = 1
    while slug in found:
        slug = f"{base}-{suffix}"
        suffix += 1
    return slug


def anchors(markdown: str) -> frozenset[str]:
    """Return every heading slug and footnote anchor in one Markdown document.

    Parameters
    ----------
    markdown : str
        The document text.

    Returns
    -------
    frozenset[str]
        Heading slugs and ``fn-<label>`` footnote anchors.
    """
    found: set[str] = set()
    fence = ""
    fence_length = 0
    for line in markdown.splitlines():
        fence, fence_length, skip = _update_fence(line, fence, fence_length)
        if skip:
            continue
        heading = _HEADING.match(line)
        if heading is not None:
            found.add(_allocate_anchor(found, heading_slug(heading.group(1))))
            continue
        footnote = _FOOTNOTE.match(line)
        if footnote is not None:
            found.add(f"fn-{footnote.group(1).lower()}")
    return frozenset(found)


def citation_targets(document: str, markdown: str) -> frozenset[str]:
    """Return ``document#anchor`` targets for one document.

    Parameters
    ----------
    document : str
        The document's repository-relative POSIX path.
    markdown : str
        The document text.

    Returns
    -------
    frozenset[str]
    """
    return frozenset(f"{document}#{anchor}" for anchor in anchors(markdown))


def _read_document(path: pathlib.Path, relative: pathlib.PurePosixPath) -> str:
    """Read one document and report failures with its repository path.

    Parameters
    ----------
    path : pathlib.Path
        The document to read.
    relative : pathlib.PurePosixPath
        The document's repository-relative path.

    Returns
    -------
    str

    Raises
    ------
    EvidenceFormatError
        If the document cannot be read or decoded.
    """
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        message = f"cannot read document: {error}"
        raise EvidenceFormatError(message, path=relative, key="") from error


def collect_citations(repository_root: pathlib.Path) -> frozenset[str]:
    """Collect citation targets for every Markdown document under ``docs``.

    Parameters
    ----------
    repository_root : pathlib.Path
        The repository root.

    Returns
    -------
    frozenset[str]
        ``PATH#ANCHOR`` targets using repository-relative POSIX paths.

    Raises
    ------
    EvidenceFormatError
        If the ``docs`` tree cannot be listed or a document cannot be read or
        decoded.
    """
    targets: set[str] = set()
    try:
        paths = sorted((repository_root / "docs").rglob("*.md"))
    except OSError as error:
        message = f"cannot list documents: {error}"
        raise EvidenceFormatError(
            message, path=pathlib.PurePosixPath("docs"), key=""
        ) from error
    for path in paths:
        relative = path.relative_to(repository_root).as_posix()
        text = _read_document(path, pathlib.PurePosixPath(relative))
        targets.update(citation_targets(relative, text))
    return frozenset(targets)


def marked_block(text: str, start: str, end: str) -> str | None:
    """Return the text between two markers, or ``None`` when either is absent.

    Parameters
    ----------
    text : str
        The document text.
    start : str
        The opening marker.
    end : str
        The closing marker.

    Returns
    -------
    str | None
        The stripped block content, or ``None``.
    """
    opening = text.find(start)
    if opening == -1:
        return None
    closing = text.find(end, opening + len(start))
    if closing == -1:
        return None
    return text[opening + len(start) : closing].strip()


def roadmap_task_ids(text: str) -> frozenset[str]:
    """Return the roadmap's task identifiers.

    Parameters
    ----------
    text : str
        The `docs/roadmap.md` text.

    Returns
    -------
    frozenset[str]
        Every dotted identifier carried by a task checkbox.
    """
    return frozenset(
        match.group(1)
        for line in text.splitlines()
        if (match := _TASK.match(line)) is not None
    )


def contract_test_node_ids(repository_root: pathlib.Path) -> frozenset[str]:
    """Return pytest node ids of contract tests, found by an AST scan.

    Parameters
    ----------
    repository_root : pathlib.Path
        The repository root.

    Returns
    -------
    frozenset[str]
        ``tests/test_contract_*.py::test_name`` identifiers for top-level
        test functions, without executing the modules.

    Raises
    ------
    EvidenceFormatError
        If the ``tests`` directory cannot be listed, a test module cannot be
        read or decoded, or a test module is not valid Python syntax.
    """
    nodes: set[str] = set()
    try:
        paths = sorted((repository_root / "tests").glob("test_contract_*.py"))
    except OSError as error:
        message = f"cannot list tests: {error}"
        raise EvidenceFormatError(
            message, path=pathlib.PurePosixPath("tests"), key=""
        ) from error
    for path in paths:
        relative = pathlib.PurePosixPath(path.relative_to(repository_root).as_posix())
        text = _read_document(path, relative)
        try:
            tree = ast.parse(text)
        except (SyntaxError, ValueError) as error:
            message = f"cannot parse test module: {error}"
            raise EvidenceFormatError(message, path=relative, key="") from error
        nodes.update(
            f"{relative.as_posix()}::{node.name}"
            for node in tree.body
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            and node.name.startswith("test_")
        )
    return frozenset(nodes)


def read_documents(
    repository_root: pathlib.Path, documents: cabc.Iterable[str]
) -> dict[str, str]:
    """Read named documents into a mapping of path to text.

    Failures surface as `EvidenceFormatError` naming the document's path.

    Parameters
    ----------
    repository_root : pathlib.Path
        The repository root.
    documents : collections.abc.Iterable[str]
        Repository-relative POSIX paths.

    Returns
    -------
    dict[str, str]
    """
    return {
        document: _read_document(
            repository_root / document, pathlib.PurePosixPath(document)
        )
        for document in documents
    }


def _mentions_decision(text: str, decision_id: str) -> bool:
    """Return whether ``text`` mentions ``decision_id`` as a whole identifier.

    Returns
    -------
    bool
    """
    pattern = rf"(?<![\w-]){re.escape(decision_id)}(?![\w-])"
    return re.search(pattern, text) is not None


def missing_decision_mentions(
    register: model.Register, documents: cabc.Mapping[str, str]
) -> tuple[str, ...]:
    """Return decision ids absent from every document each decision names.

    Parameters
    ----------
    register : contract_ratification.model.Register
        The loaded register.
    documents : collections.abc.Mapping[str, str]
        Document text keyed by its repository-relative POSIX path.

    Returns
    -------
    tuple[str, ...]
        Decision identifiers missing from all of their declared documents,
        in register order.
    """
    return tuple(
        decision.id
        for decision in register.decisions
        if not any(
            _mentions_decision(documents.get(document, ""), decision.id)
            for document in decision.documents
        )
    )
