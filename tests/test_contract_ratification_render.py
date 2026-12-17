"""Renderer, document-trace, and index-sync tests (INV-DOC-1)."""

import dataclasses
import pathlib
import typing as typ

import pytest
from contract_ratification import model, render
from contract_ratification.adapters import document_trace, toml_register

if typ.TYPE_CHECKING:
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
    text = "| A | B |\n| :--- | ---: |\n|  `x\\|y`  | z |\n"
    assert render.normalize_table(text) == (("A", "B"), ("`x\\|y`", "z")), "cells"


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
    assert not render.index_matches(RENDER_REGISTER, deleted), (
        "deleting one index row must fail the comparison"
    )

    changed_register = dataclasses.replace(
        RENDER_REGISTER,
        decisions=tuple(
            dataclasses.replace(decision, disposition=model.Disposition.RATIFIED)
            if decision.id == "CONTROL-2"
            else decision
            for decision in RENDER_REGISTER.decisions
        ),
    )
    assert not render.index_matches(changed_register, block), (
        "changing one disposition must fail the comparison"
    )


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
    documents = document_trace.read_documents(
        REPOSITORY_ROOT,
        sorted(
            document
            for decision in register.decisions
            for document in decision.documents
            if (REPOSITORY_ROOT / document).is_file()
        ),
    )
    missing = document_trace.missing_decision_mentions(register, documents)
    assert not missing, f"decision ids absent from their documents: {missing}"
    contracts = (REPOSITORY_ROOT / "docs/design-contracts.md").read_text(
        encoding="utf-8"
    )
    block = document_trace.marked_block(contracts, START_MARKER, END_MARKER)
    assert block is not None, (
        "docs/design-contracts.md must hold the ratified-contracts markers"
    )
    assert render.index_matches(register, block), (
        "the marked index must equal render_decision_index(register)"
    )


def test_document_trace_helpers_resolve_anchors_tasks_and_tests(
    tmp_path: pathlib.Path,
) -> None:
    """Anchors, roadmap tasks, contract test nodes, and document reads work."""
    assert document_trace.heading_slug("4.1. Input and fields") == (
        "41-input-and-fields"
    ), "heading slug"
    documentation = tmp_path / "docs"
    documentation.mkdir()
    guide = documentation / "guide.md"
    guide.write_text(
        "# 4.1. Input and fields\n\nBody.\n\n[^1]: A footnote.\n",
        encoding="utf-8",
    )
    anchors = document_trace.anchors(guide.read_text(encoding="utf-8"))
    assert anchors == frozenset({"41-input-and-fields", "fn-1"}), "anchors"
    assert document_trace.collect_citations(tmp_path) == frozenset({
        "docs/guide.md#41-input-and-fields",
        "docs/guide.md#fn-1",
    }), "citations"
    roadmap = "- [ ] 2.1.2. Do a task.\n- [x] 1.2.2. Do another.\n- [ ] prose\n"
    assert document_trace.roadmap_task_ids(roadmap) == frozenset({"2.1.2", "1.2.2"}), (
        "tasks"
    )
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
    assert nodes == frozenset({
        "tests/test_contract_demo.py::test_one",
        "tests/test_contract_demo.py::test_two",
    }), "contract test nodes"
    assert document_trace.read_documents(tmp_path, ["docs/guide.md"]) == {
        "docs/guide.md": guide.read_text(encoding="utf-8")
    }, "documents"
    marked = f"before {START_MARKER} body {END_MARKER} after"
    assert document_trace.marked_block(marked, START_MARKER, END_MARKER) == "body", (
        "marked"
    )

    assert (
        document_trace.marked_block("no markers", START_MARKER, END_MARKER) is None
    ), "absent markers"

    assert (
        document_trace.marked_block(f"only {START_MARKER}", START_MARKER, END_MARKER)
        is None
    ), "unclosed marker"
