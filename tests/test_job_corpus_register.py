"""Unit tests for the decision-register and roadmap Markdown adapters.

The parser tests build documents under ``tmp_path`` so every malformed case
differs from a known-good temporary document rather than a committed one. The
repository tests later load the real register, roadmap, corpus, and findings.
"""

import pathlib
import typing as typ

import pytest
from job_corpus import audit, findings, model, ports
from job_corpus.adapters import markdown_docs

if typ.TYPE_CHECKING:
    from conftest import RepositoryEvidence

RELATIVE = pathlib.PurePosixPath("docs/decision-register.md")
ROADMAP_RELATIVE = pathlib.PurePosixPath("docs/roadmap.md")
REGISTER_PATH = (
    pathlib.Path(__file__).resolve().parents[1] / "docs" / "decision-register.md"
)

_HEADER_ROW = (
    "| ID | Decision owner | Evidence tasks | Decide before | Gates |"
    " Corpus evidence | Status |"
)
_Q1_ROW = (
    "| Q1 | @leynos (project owner) | 1.1.1, gap | 5.2.2 | 5.2.2 |"
    " all | Open question |"
)
_Q3_ROW = (
    "| Q3 | @leynos (project owner) | 1.1.2, 6.1.1 | 2.1.3 | 2.1.3 |"
    " filter-missing-email, aggregate-endpoint-latency | Open question |"
)

VALID_REGISTER = (
    "# Decision register\n\n"
    "<!-- decision-register:start -->\n\n"
    f"{_HEADER_ROW}\n"
    "| --- | --- | --- | --- | --- | --- | --- |\n"
    f"{_Q1_ROW}\n"
    f"{_Q3_ROW}\n\n"
    "<!-- decision-register:end -->\n\n"
    "Caption outside the markers.\n"
)

ROADMAP = """\
# Roadmap

- [ ] 1.1.1. First task.
- [x] 4.1.2. Done task.
  - [ ] 9.9.9. Nested but still a task.

Normal text.
"""


def write_document(tmp_path: pathlib.Path, name: str, text: str) -> str:
    """Write a Markdown document and return its text.

    Returns
    -------
    str
        The written text, unchanged.
    """
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path.read_text(encoding="utf-8")


def test_valid_table_parses_every_column(tmp_path: pathlib.Path) -> None:
    """A valid marked table yields entries with comma-separated tuples."""
    text = write_document(tmp_path, "register.md", VALID_REGISTER)
    first, second = markdown_docs.load_register(text, RELATIVE)
    assert first == model.RegisterEntry(
        question=model.QuestionId.Q1,
        owner="@leynos (project owner)",
        evidence_tasks=("1.1.1", "gap"),
        decide_before="5.2.2",
        gates=("5.2.2",),
        corpus_evidence=("all",),
    ), "the Q1 row must preserve every column"
    assert second == model.RegisterEntry(
        question=model.QuestionId.Q3,
        owner="@leynos (project owner)",
        evidence_tasks=("1.1.2", "6.1.1"),
        decide_before="2.1.3",
        gates=("2.1.3",),
        corpus_evidence=("filter-missing-email", "aggregate-endpoint-latency"),
    ), "the Q3 row must preserve its comma-separated evidence"


def test_mdtablefix_padding_and_alignment_are_tolerated(tmp_path: pathlib.Path) -> None:
    """Padded rows and colon-aligned separators parse identically."""
    formatted = VALID_REGISTER.replace(
        "| --- | --- | --- | --- | --- | --- | --- |",
        "| :--- | :---: | ---: | :--- | :---: | ---: | :--- |",
    ).replace(
        "| Q1 | @leynos (project owner) | 1.1.1, gap |",
        "| Q1   | @leynos (project owner) | 1.1.1,   gap |",
    )
    text = write_document(tmp_path, "formatted.md", formatted)
    assert markdown_docs.load_register(text, RELATIVE) == (
        markdown_docs.load_register(VALID_REGISTER, RELATIVE)
    ), "padding and alignment rows must not alter the parsed rows"


@pytest.mark.parametrize(
    ("text", "message"),
    [
        pytest.param("", "register markers not found", id="empty"),
        pytest.param(
            "<!-- decision-register:start -->\n", "markers not found", id="no-end"
        ),
        pytest.param(
            "<!-- decision-register:end -->\n<!-- decision-register:start -->\n",
            "precedes the start",
            id="reversed",
        ),
        pytest.param(
            "<!-- decision-register:start -->\n"
            "<!-- decision-register:start -->\n"
            "<!-- decision-register:end -->\n",
            "register markers not found",
            id="duplicate",
        ),
    ],
)
def test_marker_defects_are_located(
    tmp_path: pathlib.Path, text: str, message: str
) -> None:
    """Missing, repeated, or reversed markers are evidence-format errors."""
    document = write_document(tmp_path, "bad.md", text)
    with pytest.raises(ports.EvidenceFormatError, match=message) as raised:
        markdown_docs.load_register(document, RELATIVE)
    assert raised.value.path == RELATIVE, "the document path must survive"


def test_unexpected_header_is_refused(tmp_path: pathlib.Path) -> None:
    """A table with the wrong columns cannot be interpreted as a register."""
    malformed = VALID_REGISTER.replace("| ID |", "| Question |", 1)
    document = write_document(tmp_path, "header.md", malformed)
    with pytest.raises(ports.EvidenceFormatError) as raised:
        markdown_docs.load_register(document, RELATIVE)
    assert raised.value.key == "header", "the header must be identified"


@pytest.mark.parametrize(
    ("row", "key", "message"),
    [
        pytest.param(
            "| Q1 | @leynos | 1.1.1 | 5.2.2 | 5.2.2 | all |",
            "Q1",
            "expected 7 cells",
            id="short-row",
        ),
        pytest.param(
            "| Q9 | @leynos | 1.1.1 | 5.2.2 | 5.2.2 | all | Open question |",
            "Q9",
            "unknown question",
            id="unknown-question",
        ),
        pytest.param(
            "| Q1 | @leynos | 1.1.1 | 5.2.2 | 5.2.2 | all |  |",
            "Q1",
            "status is empty",
            id="blank-status",
        ),
        pytest.param(
            "| Q1 | @leynos | 1.1.1 | 5.2.2, 9.9.9 | 5.2.2 | all | Open question |",
            "Q1",
            "decide-before must name one task; found 2",
            id="two-deadlines",
        ),
        pytest.param(
            "| Q1 | @leynos | 1.1.1 |  | 5.2.2 | all | Open question |",
            "Q1",
            "decide-before must name one task; found 0",
            id="no-deadline",
        ),
    ],
)
def test_malformed_rows_name_their_identifier(
    tmp_path: pathlib.Path, row: str, key: str, message: str
) -> None:
    """A short row, unknown question, or unusable deadline is refused at its ID."""
    text = VALID_REGISTER.replace(_Q1_ROW, row)
    document = write_document(tmp_path, "row.md", text)
    with pytest.raises(ports.EvidenceFormatError, match=message) as raised:
        markdown_docs.load_register(document, RELATIVE)
    assert raised.value.key == key, "the row identifier must locate the defect"


def _register_with_deadline(document: str, deadline: str) -> str:
    """Return the committed register text with Q1's deadline cell replaced.

    Returns
    -------
    str
        The edited register Markdown.
    """
    lines = document.splitlines()
    matches = [
        index for index, line in enumerate(lines) if line.lstrip().startswith("| Q1 ")
    ]
    assert matches, "the committed register must contain a Q1 row"
    index = matches[0]
    cells = [cell.strip() for cell in lines[index].strip().strip("|").split("|")]
    cells[3] = deadline
    lines[index] = "| " + " | ".join(cells) + " |"
    return "\n".join(lines) + "\n"


def test_register_markdown_rejects_a_multi_task_deadline(
    repository_evidence: RepositoryEvidence,
) -> None:
    """A second deadline token cannot be hidden from the audit by the parser."""
    document = _register_with_deadline(
        REGISTER_PATH.read_text(encoding="utf-8"), "5.2.2, 9.9.9"
    )
    with pytest.raises(ports.EvidenceFormatError) as raised:
        _audit_markdown(document, repository_evidence)
    assert raised.value.key == "Q1", "the malformed row must be named"
    message = str(raised.value)
    count_reason = "the parser must report the token count"
    flatten_reason = "a rejected deadline list must not be flattened to a single task"
    assert "decide-before must name one task; found 2" in message, count_reason
    assert "9.9.9" not in message, flatten_reason


def test_register_markdown_unknown_deadline_reaches_the_audit(
    repository_evidence: RepositoryEvidence,
) -> None:
    """A single unknown deadline survives parsing and is reported by the audit."""
    document = _register_with_deadline(
        REGISTER_PATH.read_text(encoding="utf-8"), "9.9.9"
    )
    report = _audit_markdown(document, repository_evidence)
    found = any(
        finding.kind is findings.FindingKind.REGISTER
        and finding.subject == "Q1"
        and finding.message == "unknown task 9.9.9"
        for finding in report.findings
    )
    why = "the unknown deadline task must be reported against its question"
    assert found, why


def test_roadmap_tasks_are_ordered_and_include_checked_entries() -> None:
    """Checkbox tasks keep document order and ignore ordinary bullets."""
    assert markdown_docs.load_roadmap_task_ids(ROADMAP, ROADMAP_RELATIVE) == (
        "1.1.1",
        "4.1.2",
        "9.9.9",
    ), "the roadmap parser must preserve task order"


def test_duplicate_roadmap_tasks_are_refused(tmp_path: pathlib.Path) -> None:
    """A repeated task identifier makes roadmap order ambiguous."""
    document = write_document(
        tmp_path, "roadmap.md", "- [ ] 1.1.1. One.\n- [x] 1.1.1. Again.\n"
    )
    with pytest.raises(ports.EvidenceFormatError) as raised:
        markdown_docs.load_roadmap_task_ids(document, ROADMAP_RELATIVE)
    assert raised.value.key == "1.1.1", "the duplicated task must be named"


def repository_audit(
    evidence: RepositoryEvidence,
    register: tuple[model.RegisterEntry, ...] | None = None,
) -> findings.AuditReport:
    """Audit the committed evidence, optionally substituting a register.

    Returns
    -------
    findings.AuditReport
        The ordered findings and contract verdict.
    """
    chosen = evidence.register if register is None else register
    return audit.audit_corpus(
        evidence.jobs,
        chosen,
        evidence.task_ids,
        evidence.findings_text,
    )


def _audit_markdown(
    markdown: str, evidence: RepositoryEvidence
) -> findings.AuditReport:
    """Parse register Markdown through its public loader, then audit it.

    Returns
    -------
    findings.AuditReport
        The audit findings for the parsed register.
    """
    parsed = markdown_docs.load_register(markdown, RELATIVE)
    return repository_audit(evidence, parsed)


def test_repository_register_is_complete_and_consistent(
    repository_evidence: RepositoryEvidence,
) -> None:
    """The committed register and corpus must pass every audit rule."""
    report = repository_audit(repository_evidence)
    assert not report.findings, report.findings
    assert report.verdict is findings.Verdict.PROCEED, report.verdict
    assert {row.question for row in repository_evidence.register} == set(
        model.QuestionId
    ), "every open question must have a register row"


def test_repository_audit_reports_missing_q5(
    repository_evidence: RepositoryEvidence,
) -> None:
    """Deleting Q5's row must make the audit name Q5 as unowned."""
    without_q5 = tuple(
        row
        for row in repository_evidence.register
        if row.question is not model.QuestionId.Q5
    )
    report = repository_audit(repository_evidence, without_q5)
    why = "removing Q5 must produce a register finding naming Q5"
    assert any(
        finding.subject == "Q5"
        and finding.kind is findings.FindingKind.REGISTER
        and finding.message == "has no owner"
        for finding in report.findings
    ), why
    assert report.verdict is findings.Verdict.PROCEED, (
        "a missing register row is evidence debt, not a contract contradiction"
    )


def test_repository_audit_rejects_unknown_roadmap_task(
    repository_evidence: RepositoryEvidence,
) -> None:
    """A gate naming a task absent from the roadmap must be reported."""
    mutated = tuple(
        model.RegisterEntry(
            row.question,
            row.owner,
            row.evidence_tasks,
            row.decide_before,
            (*row.gates, "9.9.9") if row.question is model.QuestionId.Q4 else row.gates,
            row.corpus_evidence,
        )
        for row in repository_evidence.register
    )
    report = repository_audit(repository_evidence, mutated)
    assert any(
        finding.message == "unknown task 9.9.9" for finding in report.findings
    ), "the unknown roadmap task must be named"


def test_repository_job_corpus_verdict_matches_audit(
    repository_evidence: RepositoryEvidence,
) -> None:
    """The findings document's verdict line must agree with the audit."""
    report = repository_audit(repository_evidence)
    expected = "Verdict: proceed to 1.1.2 with OBS-01, OBS-02, and OBS-03 as its agenda"
    assert expected in repository_evidence.findings_text, (
        "the verdict line must be present"
    )
    assert report.verdict is findings.Verdict.PROCEED, "the audit must agree"


def test_repository_job_directories_hold_a_proposed_program(
    corpus_root: pathlib.Path, repository_jobs: tuple[model.CorpusJob, ...]
) -> None:
    """Every job's proposed program file is labelled as not executable."""
    for job in repository_jobs:
        program = corpus_root / job.program.path
        assert program.is_file(), f"{job.job_id} names no proposed program"
        text = program.read_text(encoding="utf-8")
        assert "Proposed pokie program: not executable" in text, job.job_id
