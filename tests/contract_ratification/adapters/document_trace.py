"""Trace repository documents and declarations into resolvable identifiers.

This adapter reads Markdown documents, the roadmap, and test modules, and
returns the anchor, task, and pytest node identifiers that evidence references
resolve against.
"""

import ast
import re
import typing as typ

if typ.TYPE_CHECKING:  # pragma: no cover - type-checking imports only.
    import collections.abc as cabc
    import pathlib

    from contract_ratification import model

_HEADING = re.compile(r"^#{1,6}\s+(.*?)\s*#*\s*$")
_FOOTNOTE = re.compile(r"^\[\^([^\]]+)\]:")
_TASK = re.compile(r"^\s*[-*]\s+\[[ xX]\]\s+([0-9]+(?:\.[0-9]+)*)\.")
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
    for line in markdown.splitlines():
        heading = _HEADING.match(line)
        if heading is not None:
            found.add(heading_slug(heading.group(1)))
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
    """
    targets: set[str] = set()
    for path in sorted((repository_root / "docs").rglob("*.md")):
        relative = path.relative_to(repository_root).as_posix()
        targets.update(citation_targets(relative, path.read_text(encoding="utf-8")))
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
    """
    nodes: set[str] = set()
    for path in sorted((repository_root / "tests").glob("test_contract_*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        relative = path.relative_to(repository_root).as_posix()
        nodes.update(
            f"{relative}::{node.name}"
            for node in tree.body
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            and node.name.startswith("test_")
        )
    return frozenset(nodes)


def read_documents(
    repository_root: pathlib.Path, documents: cabc.Iterable[str]
) -> dict[str, str]:
    """Read named documents into a mapping of path to text.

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
        document: (repository_root / document).read_text(encoding="utf-8")
        for document in documents
    }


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
            decision.id in documents.get(document, "")
            for document in decision.documents
        )
    )
