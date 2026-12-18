"""Render and compare the ratified-decision table index.

The domain projects register decisions into `render.DecisionIndexRow` values;
this adapter owns table syntax, escaping, parsing, and marker extraction.
"""

import re

from contract_ratification import model, render
from contract_ratification.adapters import document_trace

START_MARKER = "<!-- ratified-contracts:start -->"
"""The opening marker of the ratified decision index."""

END_MARKER = "<!-- ratified-contracts:end -->"
"""The closing marker of the ratified decision index."""

_SEPARATOR = re.compile(r"^:?-+:?$")
_HEADER = ("Decision", "Area", "Disposition", "Owner verdict", "Decided on")


def escape_cell(text: str) -> str:
    r"""Escape backslashes and pipes so a cell survives table parsing.

    Parameters
    ----------
    text : str
        Raw cell text.

    Returns
    -------
    str
        Text with backslashes doubled and pipes escaped.

    Examples
    --------
    A pipe is escaped before the cell is placed in a row::

        escaped = escape_cell("a|b")
        assert escaped == r"a\|b"
    """
    return text.replace("\\", r"\\").replace("|", r"\|")


def _format_row(row: render.DecisionIndexRow) -> tuple[str, ...]:
    """Format one domain index row as escaped table cells.

    Returns
    -------
    tuple[str, ...]
    """
    owner = row.owner_verdict.value if row.owner_verdict else "n/a"
    decided = row.decided_on or "-"
    return (
        f"`{row.identifier}`",
        row.area.value,
        row.disposition.value,
        owner,
        decided,
    )


def render_decision_index(register: model.Register) -> str:
    """Render the register's decisions as a Markdown table.

    Parameters
    ----------
    register : model.Register
        The register whose decisions and area verdicts are rendered.

    Returns
    -------
    str
        Header, separator, and one row per decision, ordered by area and
        numeric identifier.

    Examples
    --------
    A decision without an area verdict renders its pending owner verdict::

        | Decision | Area | Disposition | Owner verdict | Decided on |
        | --- | --- | --- | --- | --- |
        | `SCOPE-1` | scope | amended | pending | - |
    """
    lines = [
        "| " + " | ".join(_HEADER) + " |",
        "| " + " | ".join("---" for _ in _HEADER) + " |",
    ]
    for row in render.decision_index_rows(register):
        cells = tuple(escape_cell(cell) for cell in _format_row(row))
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def _split_cells(line: str) -> tuple[str, ...]:
    """Split one Markdown table row on pipes not immediately escaped.

    A pipe immediately preceded by a backslash stays in the cell, matching
    GitHub's table parser even when that backslash is itself escaped.

    Returns
    -------
    tuple[str, ...]
    """
    stripped = line.strip().removeprefix("|")
    if stripped.endswith("|") and not stripped.endswith(r"\|"):
        stripped = stripped.removesuffix("|")
    cells: list[str] = []
    current: list[str] = []
    previous = ""
    for char in stripped:
        if char == "|" and previous != "\\":
            cells.append("".join(current).strip())
            current = []
        else:
            current.append(char)
        previous = char
    cells.append("".join(current).strip())
    return tuple(cells)


def normalize_table(text: str) -> tuple[tuple[str, ...], ...]:
    r"""Normalize a Markdown table to trimmed cell rows, ignoring separators.

    Parameters
    ----------
    text : str
        Table text, with or without surrounding prose.

    Returns
    -------
    tuple[tuple[str, ...], ...]
        Every table row with cells trimmed; separator rows are dropped.

    Examples
    --------
    >>> normalize_table("| A | B |\n| --- | --- |\n| `x\\|y` | z |")
    (('A', 'B'), ('`x\\\\|y`', 'z'))
    """
    rows: list[tuple[str, ...]] = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped.startswith("|"):
            continue
        cells = _split_cells(stripped)
        if all(_SEPARATOR.match(cell) for cell in cells):
            continue
        rows.append(cells)
    return tuple(rows)


def index_matches(register: model.Register, document: str) -> bool:
    """Return whether a document's marked index equals the rendered register.

    Parameters
    ----------
    register : model.Register
        The register whose rendered index is compared.
    document : str
        Document text that must contain the decision-index markers.

    Returns
    -------
    bool
        Whether the marked block and rendered index have equal normalized rows.

    Examples
    --------
    A document without the markers cannot match::

        assert not index_matches(register, "# No index")
    """
    block = document_trace.marked_block(document, START_MARKER, END_MARKER)
    if block is None:
        return False
    return normalize_table(block) == normalize_table(render_decision_index(register))
