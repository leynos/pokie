"""Renderer, document-trace, and index-sync tests (INV-DOC-1)."""

import dataclasses
import pathlib
import typing as typ

import pytest
from contract_ratification import model, render
from contract_ratification.adapters import document_trace, toml_register

if typ.TYPE_CHECKING:  # pragma: no cover - type-checking imports only.
    from syrupy.assertion import SnapshotAssertion

REPOSITORY_ROOT = pathlib.Path(__file__).resolve().parents[1]
"""The checkout root, which the repository register and documents live under."""

RENDER_FIXTURE_RELATIVE = pathlib.PurePosixPath("tests/data/render_register.toml")
"""The rendering fixture's path relative to the checkout root."""

RENDER_REGISTER = toml_register.load_register(
    (REPOSITORY_ROOT / RENDER_FIXTURE_RELATIVE).read_text(encoding="utf-8"),
    RENDER_FIXTURE_RELATIVE,
)
"""The fixture register that exercises escaping, long cells, and ordering."""

REGISTER_RELATIVE = pathlib.PurePosixPath("tests/contract_ratification/register.toml")
"""The repository register's path relative to the checkout root."""

START_MARKER = "<!-- ratified-contracts:start -->"
"""The opening marker of the ratified decision index."""

END_MARKER = "<!-- ratified-contracts:end -->"
"""The closing marker of the ratified decision index."""


def marked_document(rendered: str) -> str:
    """Embed a rendered index between the ratified-contract markers.

    Parameters
    ----------
    rendered : str
        The Markdown decision index to embed.

    Returns
    -------
    str
        A synthetic design-contracts document holding the index.
    """
    return (
        "# Design contracts\n\n"
        f"{START_MARKER}\n{rendered}\n{END_MARKER}\n\n"
        "## Following section\n"
    )


def test_the_renderer_escapes_pipes_and_orders_identifiers() -> None:
    """Pipes are escaped; identifiers are backticked and numerically ordered."""
    rendered = render.render_decision_index(RENDER_REGISTER)
    rows = render.normalize_table(rendered)
    identifiers = [row[0] for row in rows[1:]]
    expected = ["`SCOPE-1`", "`INPUT-1`", "`CONTROL-2`", "`CONTROL-10`"]
    assert identifiers == expected, "areas order rows and suffixes sort numerically"
    control_row = rows[3]
    assert control_row[3] == "accepted", "the verdict namespace is shown"
    assert r"\|" in control_row[4], "a pipe inside a cell must be escaped"
    assert len(control_row[4]) > 80, "long cells must survive normalization"
    assert rows[2][3] == "n/a", "an area without a verdict renders n/a"
    assert rows[2][4] == "-", "an area without a date renders a dash"


def test_render_decision_index_snapshot(snapshot: SnapshotAssertion) -> None:
    """The fixture register's rendered index is stable."""
    assert render.render_decision_index(RENDER_REGISTER) == snapshot, "snapshot"


def test_normalize_table_trims_cells_and_ignores_separators() -> None:
    """Cell padding and separator rows cannot change a comparison."""
    text = "prose\n| A | B |\n| :--- | ---: |\n|  `x\\|y`  | z |\n| tail\\\n"
    expected = (("A", "B"), ("`x\\|y`", "z"), ("tail\\",))
    why = "prose lines are skipped and trailing backslashes survive"
    assert render.normalize_table(text) == expected, why


def test_index_comparison_detects_a_deleted_row_or_changed_disposition() -> None:
    """INV-DOC-1's red step: deleting a row and changing a disposition both fail."""
    rendered = render.render_decision_index(RENDER_REGISTER)
    document = marked_document(rendered)
    block = document_trace.marked_block(document, START_MARKER, END_MARKER)
    assert block is not None, "the synthetic document must hold the index"
    assert render.index_matches(RENDER_REGISTER, block), "the clean index matches"

    lines = [line for line in document.splitlines() if "`SCOPE-1`" not in line]
    deleted = document_trace.marked_block("\n".join(lines), START_MARKER, END_MARKER)
    assert deleted is not None, "the deleted document must hold the markers"
    why = "deleting one index row must fail the comparison"
    assert not render.index_matches(RENDER_REGISTER, deleted), why

    changed_register = dataclasses.replace(
        RENDER_REGISTER,
        decisions=tuple(
            dataclasses.replace(decision, disposition=model.Disposition.RATIFIED)
            if decision.id == "CONTROL-2"
            else decision
            for decision in RENDER_REGISTER.decisions
        ),
    )
    why = "changing one disposition must fail the comparison"
    assert not render.index_matches(changed_register, block), why


def _repository_documents(register: model.Register) -> dict[str, str]:
    """Read the existing documents the register's decisions name.

    Returns
    -------
    dict[str, str]
    """
    return document_trace.read_documents(
        REPOSITORY_ROOT,
        sorted(
            document
            for decision in register.decisions
            for document in decision.documents
            if (REPOSITORY_ROOT / document).is_file()
        ),
    )


def _contracts_index_block() -> str | None:
    """Return the marked decision index block in docs/design-contracts.md.

    Returns
    -------
    str | None
    """
    contracts = (REPOSITORY_ROOT / "docs/design-contracts.md").read_text(
        encoding="utf-8"
    )
    return document_trace.marked_block(contracts, START_MARKER, END_MARKER)


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="awaiting contract documents (EP-M5)",
)
def test_contract_index_matches_register() -> None:
    """Decision ids appear in their documents and the marked index matches."""
    register = toml_register.load_register_file(
        REPOSITORY_ROOT / REGISTER_RELATIVE, REGISTER_RELATIVE
    )
    missing = document_trace.missing_decision_mentions(
        register, _repository_documents(register)
    )
    block = _contracts_index_block()
    matches = block is not None and render.index_matches(register, block)
    marker_why = "docs/design-contracts.md must hold the ratified-contracts markers"
    match_why = "the marked index must equal render_decision_index(register)"
    why = match_why if block is not None else marker_why
    reasons = []
    if missing:
        reasons.append(f"decision ids absent from their documents: {missing}")
    if not matches:
        reasons.append(why)
    failure = "; ".join(reasons)
    assert not failure, failure


def _write_guide(tmp_path: pathlib.Path) -> pathlib.Path:
    """Write the guide document used by the trace helper tests.

    Returns
    -------
    pathlib.Path
    """
    documentation = tmp_path / "docs"
    documentation.mkdir()
    guide = documentation / "guide.md"
    guide.write_text(
        "# 4.1. Input and fields\n\nBody.\n\n[^1]: A footnote.\n",
        encoding="utf-8",
    )
    return guide


def test_document_trace_resolves_anchors_citations_and_tasks(
    tmp_path: pathlib.Path,
) -> None:
    """Anchors, citations, roadmap tasks, and document reads work."""
    slug = document_trace.heading_slug("4.1. Input and fields")
    assert slug == "41-input-and-fields", "heading slug"
    guide = _write_guide(tmp_path)
    text = guide.read_text(encoding="utf-8")
    anchors = document_trace.anchors(text)
    assert anchors == frozenset({"41-input-and-fields", "fn-1"}), "anchors"
    citations = frozenset({
        "docs/guide.md#41-input-and-fields",
        "docs/guide.md#fn-1",
    })
    assert document_trace.collect_citations(tmp_path) == citations, "citations"
    roadmap = "- [ ] 2.1.2. Do a task.\n- [x] 1.2.2. Do another.\n- [ ] prose\n"
    expected_tasks = frozenset({"2.1.2", "1.2.2"})
    assert document_trace.roadmap_task_ids(roadmap) == expected_tasks, "tasks"
    expected_docs = {"docs/guide.md": text}
    read_docs = document_trace.read_documents(tmp_path, ["docs/guide.md"])
    assert read_docs == expected_docs, "documents"


def test_document_trace_lists_contract_test_nodes(tmp_path: pathlib.Path) -> None:
    """Contract test nodes come from test functions in test_contract modules."""
    tests = tmp_path / "tests"
    tests.mkdir()
    (tests / "test_contract_demo.py").write_text(
        "def test_one():\n    pass\n\n"
        "def helper():\n    pass\n\n"
        "async def test_two():\n    pass\n",
        encoding="utf-8",
    )
    (tests / "helper.py").write_text(
        "def test_ignored():\n    pass\n", encoding="utf-8"
    )
    nodes = document_trace.contract_test_node_ids(tmp_path)
    expected_nodes = frozenset({
        "tests/test_contract_demo.py::test_one",
        "tests/test_contract_demo.py::test_two",
    })
    assert nodes == expected_nodes, "contract test nodes"


def test_document_trace_marked_block_handles_markers() -> None:
    """Marked blocks are extracted, and absent or unclosed markers give None."""
    marked = f"before {START_MARKER} body {END_MARKER} after"
    block = document_trace.marked_block(marked, START_MARKER, END_MARKER)
    assert block == "body", "marked"
    absent = document_trace.marked_block("no markers", START_MARKER, END_MARKER)
    assert absent is None, "absent markers"
    unclosed = document_trace.marked_block(
        f"only {START_MARKER}", START_MARKER, END_MARKER
    )
    assert unclosed is None, "unclosed marker"
