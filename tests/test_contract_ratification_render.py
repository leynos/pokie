"""Renderer, document-trace, and index-sync tests (INV-DOC-1)."""

import dataclasses
import pathlib
import typing as typ

import hypothesis as hyp
from contract_ratification import model, render
from contract_ratification.adapters import decision_index, document_trace, toml_register
from contract_ratification.adapters.decision_index import END_MARKER, START_MARKER
from hypothesis import strategies as st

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
    domain_rows = render.decision_index_rows(RENDER_REGISTER)
    domain_ids = [row.identifier for row in domain_rows]
    expected_ids = ["SCOPE-1", "INPUT-1", "CONTROL-2", "CONTROL-10"]
    assert domain_ids == expected_ids, "domain rows order identifiers"
    assert domain_rows[1].owner_verdict is None, "an area without verdict has no owner"
    assert domain_rows[1].decided_on is None, "an area without verdict has no date"
    rendered = decision_index.render_decision_index(RENDER_REGISTER)
    rows = decision_index.normalize_table(rendered)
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
    rendered = decision_index.render_decision_index(RENDER_REGISTER)
    assert rendered == snapshot, "snapshot"


def test_normalize_table_trims_cells_and_ignores_separators() -> None:
    """Cell padding and separator rows cannot change a comparison."""
    text = "prose\n| A | B |\n| :--- | ---: |\n|  `x\\|y`  | z |\n| tail\\\n"
    expected = (("A", "B"), ("`x\\|y`", "z"), ("tail\\",))
    why = "prose lines are skipped and trailing backslashes survive"
    assert decision_index.normalize_table(text) == expected, why


def test_normalize_table_keeps_backslash_preceded_pipes_in_one_cell() -> None:
    """A pipe immediately preceded by backslashes is not a cell separator."""
    row = r"| A | foo\\|bar |"
    expected = (("A", r"foo\\|bar"),)
    assert decision_index.normalize_table(row) == expected, (
        "GitHub keeps the backslash-pipe sequence inside one cell"
    )


_CELL_TEXT = st.text(
    alphabet=st.characters(blacklist_categories=("Cc", "Cs", "Zs", "Zl", "Zp"))
)
"""Arbitrary trimmed, single-line cell text including pipes and backslashes."""

_AREA_SUFFIX = st.tuples(
    st.sampled_from(tuple(model.ContractArea)),
    st.integers(min_value=0, max_value=1_000_000),
)
"""An area paired with a numeric decision suffix."""


def _expected_escaped_cell(cell: str) -> str:
    """Return the escaped table text for a raw cell, independently of parser.

    Returns
    -------
    str
    """
    pieces: list[str] = []
    for char in cell:
        match char:
            case "\\":
                pieces.append("\\\\")
            case "|":
                pieces.append("\\|")
            case _:
                pieces.append(char)
    return "".join(pieces)


@hyp.given(cell=_CELL_TEXT)
@hyp.example(cell="")
@hyp.example(cell="a|b")
@hyp.example(cell=r"a\|b")
@hyp.example(cell=r"a\\|b")
@hyp.example(cell="tail\\")
@hyp.example(cell="tail\\\\")
def test_escaped_table_cells_round_trip_through_normalization(cell: str) -> None:
    """Arbitrary escaped cells survive normalization unchanged."""
    expected = _expected_escaped_cell(cell)
    row = f"| {decision_index.escape_cell(cell)} | other |"
    normalized = decision_index.normalize_table(row)
    assert normalized == ((expected, "other"),), "escaped cell text round-trips"


@hyp.given(cases=st.lists(_AREA_SUFFIX, min_size=1, max_size=20))
def test_decision_rows_order_by_area_and_numeric_suffix(
    cases: list[tuple[model.ContractArea, int]],
) -> None:
    """Rows order by area and numeric identifier suffix."""
    decisions = tuple(
        model.Decision(
            id=f"{area.prefix}-{suffix}",
            area=area,
            rule="rule",
            disposition=model.Disposition.RATIFIED,
            proposal="proposal",
            documents=(),
            counterexamples=(),
            evidence=(),
            discharged_by=(),
        )
        for area, suffix in cases
    )
    register = model.Register(
        verdicts=(), decisions=decisions, counterexamples=(), probes=()
    )
    area_order = {area: index for index, area in enumerate(model.ContractArea)}
    expected = [
        f"{area.prefix}-{suffix}"
        for area, suffix in sorted(
            cases,
            key=lambda pair: (
                area_order[pair[0]],
                pair[1],
                f"{pair[0].prefix}-{pair[1]}",
            ),
        )
    ]
    rows = render.decision_index_rows(register)
    assert [row.identifier for row in rows] == expected, "rows sort by area and number"


def test_index_comparison_detects_a_deleted_row_or_changed_disposition() -> None:
    """INV-DOC-1's red step: deleting a row and changing a disposition both fail."""
    rendered = decision_index.render_decision_index(RENDER_REGISTER)
    document = marked_document(rendered)
    why = "the clean index matches"
    assert decision_index.index_matches(RENDER_REGISTER, document), why
    why = "a document without markers cannot match"
    assert not decision_index.index_matches(RENDER_REGISTER, "no markers"), why

    lines = [line for line in document.splitlines() if "`SCOPE-1`" not in line]
    deleted_document = "\n".join(lines)
    why = "deleting one index row must fail the comparison"
    assert not decision_index.index_matches(RENDER_REGISTER, deleted_document), why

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
    assert not decision_index.index_matches(changed_register, document), why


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


def _contracts_document() -> str:
    """Return the design-contracts document text.

    Returns
    -------
    str
    """
    return (REPOSITORY_ROOT / "docs/design-contracts.md").read_text(encoding="utf-8")


def test_contract_index_matches_register() -> None:
    """Decision ids appear in their documents and the marked index matches."""
    register = toml_register.load_register_file(
        REPOSITORY_ROOT / REGISTER_RELATIVE, REGISTER_RELATIVE
    )
    missing = document_trace.missing_decision_mentions(
        register, _repository_documents(register)
    )
    contracts = _contracts_document()
    block = document_trace.marked_block(contracts, START_MARKER, END_MARKER)
    matches = decision_index.index_matches(register, contracts)
    marker_why = "docs/design-contracts.md must hold the ratified-contracts markers"
    match_why = (
        "the marked index must equal decision_index.render_decision_index(register)"
    )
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


def test_document_trace_ignores_fences_and_suffixes_repeated_headings() -> None:
    """Fenced examples are literal, and repeated headings get numeric suffixes."""
    markdown = (
        "# Real\n\n"
        "````markdown\n"
        "```text\n"
        "# Evidence\n"
        "```\n"
        "````\n\n"
        "## Evidence\n\n"
        "## Evidence\n\n"
        "## Evidence\n"
    )
    assert document_trace.anchors(markdown) == frozenset({
        "real",
        "evidence",
        "evidence-1",
        "evidence-2",
    }), "fenced headings are skipped and repeats are suffixed"
    fenced_note = "```\n# Evidence\n[^1]: fenced\n```\n"
    assert not document_trace.anchors(fenced_note), "fenced notes are literal"


def test_missing_decision_mentions_require_whole_identifiers(
    ratified_register_text: str,
) -> None:
    """A longer identifier such as INPUT-10 cannot satisfy INPUT-1."""
    register = toml_register.load_register(
        ratified_register_text, RENDER_FIXTURE_RELATIVE
    )
    documents: dict[str, set[str]] = {}
    for decision in register.decisions:
        for document in decision.documents:
            documents.setdefault(document, set()).add(decision.id)
    documents["docs/pokie-design.md"].discard("SCOPE-1")
    texts = {document: ", ".join(sorted(ids)) for document, ids in documents.items()}
    texts["docs/pokie-design.md"] += ", SCOPE-10"
    assert document_trace.missing_decision_mentions(register, texts) == ("SCOPE-1",), (
        "SCOPE-10 must not satisfy SCOPE-1"
    )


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
