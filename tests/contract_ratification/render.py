"""Render and compare the ratified-decision index.

The index carries only identifiers, areas, dispositions, owner verdicts, and
dates. Every cell escapes ``|`` so `mdtablefix` never skips the table, and
comparison splits on unescaped pipes, trims cells, and ignores separator rows.
"""

import re

from contract_ratification import model

_SEPARATOR = re.compile(r"^:?-+:?$")
_SUFFIX = re.compile(r"-([0-9]+)$")
_HEADER = ("Decision", "Area", "Disposition", "Owner verdict", "Decided on")


def _escape(text: str) -> str:
    """Escape a cell so an embedded pipe cannot split its table row.

    Returns
    -------
    str
    """
    return text.replace("|", r"\|")


def _sort_key(decision: model.Decision) -> tuple[int, int, str]:
    """Order decisions by area, then numerically by identifier suffix.

    Returns
    -------
    tuple[int, int, str]
    """
    area_order = list(model.ContractArea).index(decision.area)
    suffix = _SUFFIX.search(decision.id)
    number = int(suffix.group(1)) if suffix else 0
    return (area_order, number, decision.id)


def _verdict_for(
    register: model.Register, area: model.ContractArea
) -> model.AreaVerdict | None:
    """Return the first area verdict naming ``area``, if there is one.

    Returns
    -------
    model.AreaVerdict | None
    """
    return next((v for v in register.verdicts if v.area is area), None)


def _row(register: model.Register, decision: model.Decision) -> tuple[str, ...]:
    """Return one decision's index cells, unescaped except for pipes.

    Returns
    -------
    tuple[str, ...]
    """
    verdict = _verdict_for(register, decision.area)
    owner = verdict.owner_verdict.value if verdict else "n/a"
    decided = verdict.decided_on if verdict and verdict.decided_on else "-"
    return (
        f"`{decision.id}`",
        decision.area.value,
        decision.disposition.value,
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
    A decision without an accepted verdict renders its pending owner verdict::

        | Decision | Area | Disposition | Owner verdict | Decided on |
        | --- | --- | --- | --- | --- |
        | `SCOPE-1` | scope | amended | pending | - |
    """
    lines = [
        "| " + " | ".join(_HEADER) + " |",
        "| " + " | ".join("---" for _ in _HEADER) + " |",
    ]
    for decision in sorted(register.decisions, key=_sort_key):
        cells = tuple(_escape(cell) for cell in _row(register, decision))
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def _split_cells(line: str) -> tuple[str, ...]:
    """Split one Markdown table row on unescaped pipes, trimming cells.

    Returns
    -------
    tuple[str, ...]
    """
    stripped = line.strip().removeprefix("|")
    if stripped.endswith("|") and not stripped.endswith(r"\|"):
        stripped = stripped.removesuffix("|")
    cells: list[str] = []
    current: list[str] = []
    escaped = False
    for char in stripped:
        if escaped:
            current.extend(("\\", char))
            escaped = False
        elif char == "\\":
            escaped = True
        elif char == "|":
            cells.append("".join(current).strip())
            current = []
        else:
            current.append(char)
    if escaped:
        current.append("\\")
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


def index_matches(register: model.Register, block: str) -> bool:
    """Return whether a marked index block equals the rendered register.

    Parameters
    ----------
    register : model.Register
        The register whose rendered index is compared.
    block : str
        Markdown expected to hold the decision index.

    Returns
    -------
    bool
        Whether the normalized block and rendered index have equal rows.
    """
    return normalize_table(block) == normalize_table(render_decision_index(register))
