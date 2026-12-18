"""Policy tests for the ratification register (INV-REG-1 and INV-REG-2).

The repository register is seeded with pending owner verdicts, so its
ratification test is a strict xfail until EP-M4. Everything else runs against
the fixture register, which audits as `ratified` against a stub evidence
index.
"""

import json
import pathlib

import pytest
from contract_ratification import model, policy
from contract_ratification.adapters import (
    document_trace,
    probe_runner,
    repository_evidence,
    toml_register,
)
from job_corpus import model as corpus_model
from job_corpus import ports
from job_corpus.adapters import process_runner

REPOSITORY_ROOT = pathlib.Path(__file__).resolve().parents[1]
"""The checkout root, which document and roadmap lookups resolve against."""

REGISTER_RELATIVE = pathlib.PurePosixPath("tests/contract_ratification/register.toml")
"""The seeded repository register's path relative to the checkout root."""

FIXTURE_RELATIVE = pathlib.PurePosixPath("tests/data/ratified_register.toml")
"""The fixture register's path relative to the checkout root."""

FIXTURE_TEXT = (REPOSITORY_ROOT / FIXTURE_RELATIVE).read_text(encoding="utf-8")
"""The fixture register, known to audit as `ratified`."""

DEFECTS: list[dict[str, str]] = json.loads(
    (REPOSITORY_ROOT / "tests/data/register_defects.json").read_text(encoding="utf-8")
)
"""Each mutation of the fixture register and its single expected finding."""


def fixture_register() -> model.Register:
    """Return the fixture register loaded under its repository-relative path.

    Returns
    -------
    model.Register
        The register that audits as `ratified` against `stub_evidence`.
    """
    return toml_register.load_register(FIXTURE_TEXT, FIXTURE_RELATIVE)


def stub_evidence(register: model.Register) -> model.EvidenceIndex:
    """Build the stub evidence index the fixture register already satisfies.

    Every probe outcome matches the fixture's declared expectation, and every
    other identifier the fixture references is present. A mutated register
    therefore fails only on the identifier or expectation it changed.

    Parameters
    ----------
    register : model.Register
        The known-good fixture register.

    Returns
    -------
    model.EvidenceIndex
        The identifiers the fixture references, plus its probe outcomes.
    """
    outcomes = {
        probe.id: corpus_model.ObservedOutcome(
            stdout=probe.expected_stdout.encode("utf-8"),
            stderr=b"",
            exit_status=probe.expected_status,
        )
        for probe in register.probes
    }
    return model.EvidenceIndex(
        probe_outcomes=outcomes,
        cases=frozenset({"sample/row"}),
        observations=frozenset({"OBS-08"}),
        tests=frozenset({
            "tests/test_contract_scope.py::test_one_unit_keeps_all_annotations",
            (
                "tests/test_contract_binding.py::"
                "test_binding_transaction_preserves_prior_state"
            ),
        }),
        citations=frozenset({
            "docs/pokie-design.md#43-control-transfer",
            "docs/pokie-design.md#31-program-structure",
        }),
        task_ids=frozenset({"2.1.1", "2.1.2", "2.1.3", "2.2.1", "2.2.2", "3.2.1"}),
    )


def mutated_register(row: dict[str, str]) -> tuple[model.Register, model.EvidenceIndex]:
    """Return the fixture register with one seeded defect and its stub index.

    Parameters
    ----------
    row : dict[str, str]
        One seeded-defect row, whose ``old`` text occurs once in the fixture.

    Returns
    -------
    tuple[model.Register, model.EvidenceIndex]
        The mutated register and the stub evidence it is audited against.
    """
    assert row["old"] in FIXTURE_TEXT, f"mutation must target the fixture: {row}"
    text = FIXTURE_TEXT.replace(row["old"], row["new"], 1)
    return (
        toml_register.load_register(text, FIXTURE_RELATIVE),
        stub_evidence(fixture_register()),
    )


def test_the_fixture_register_audits_as_ratified() -> None:
    """The fixture's clean rows are the table's control: no findings at all."""
    register = fixture_register()
    report = policy.audit_register(register, stub_evidence(register))
    why = f"the clean fixture must audit clean, got {report.findings}"
    assert report.verdict is model.RatificationVerdict.RATIFIED, why
    assert not report.findings, why


@pytest.mark.parametrize(
    "row",
    [pytest.param(row, id=row["name"]) for row in DEFECTS if row["old"]],
)
def test_each_seeded_defect_yields_exactly_one_finding(
    row: dict[str, str],
) -> None:
    """Every seeded defect produces exactly one finding naming its subject."""
    register, evidence = mutated_register(row)
    report = policy.audit_register(register, evidence)
    why = f"{row['name']}: findings were {report.findings}"
    assert len(report.findings) == 1, why
    (found,) = report.findings
    assert (found.kind.value, found.subject) == (row["kind"], row["subject"]), why


def test_every_seeded_defect_kind_and_finding_kind_is_covered() -> None:
    """The table covers every finding kind and every seeded defect kind."""
    table_kinds = {row["kind"] for row in DEFECTS if row["old"]}
    why = f"the table must seed every finding kind, got {sorted(table_kinds)}"
    assert table_kinds == {kind.value for kind in model.FindingKind}, why
    register = fixture_register()
    evidence = stub_evidence(register)
    observed = {
        finding.kind.value
        for row in DEFECTS
        if row["old"]
        for finding in policy.audit_register(*mutated_register(row)).findings
    }
    assert observed == table_kinds, why
    verdict = policy.audit_register(register, evidence).verdict
    clean_why = "the unmutated fixture must remain ratified"
    assert verdict is model.RatificationVerdict.RATIFIED, clean_why


CONDITIONS: tuple[tuple[bool, bool, bool, bool], ...] = tuple(
    (has_falsification, has_evidence_defect, has_pending_owner, is_accepted)
    for has_falsification in (False, True)
    for has_evidence_defect in (False, True)
    for has_pending_owner in (False, True)
    for is_accepted in (False, True)
)
"""Every combination of the four verdict conditions."""


def expected_verdict(conditions: tuple[bool, bool, bool, bool]) -> str:
    """Return the precedence-derived verdict for one truth-table row.

    Returns
    -------
    str
    """
    falsification, evidence_defect, pending_owner, accepted = conditions
    if falsification:
        return "revise-contracts"
    if evidence_defect:
        return "revise-evidence"
    if pending_owner or not accepted:
        return "pending-owner"
    return "ratified"


@pytest.mark.parametrize(
    ("conditions", "expected"),
    [(row, expected_verdict(row)) for row in CONDITIONS],
)
def test_verdict_precedence_truth_table(
    conditions: tuple[bool, bool, bool, bool], expected: str
) -> None:
    """The verdict is the first precedence condition that holds."""
    reported = policy.derive_verdict(model.VerdictConditions(*conditions))
    assert reported.value == expected, f"conditions {conditions}"


def flipped_condition(
    row: tuple[bool, bool, bool, bool], index: int
) -> tuple[bool, bool, bool, bool]:
    """Return one truth-table row with a single condition forced to False.

    Returns
    -------
    tuple[bool, bool, bool, bool]
    """
    values = list(row)
    values[index] = False
    return (values[0], values[1], values[2], values[3])


@pytest.mark.parametrize("index", range(4))
def test_each_precedence_condition_alone_changes_the_verdict(index: int) -> None:
    """Each condition changes the verdict in at least one truth-table row."""
    changed = [
        row
        for row in CONDITIONS
        if expected_verdict(row) != expected_verdict(flipped_condition(row, index))
    ]
    why = f"condition {index} must be load-bearing in some row"
    assert changed, why


def test_the_repository_register_loads_with_pending_verdicts() -> None:
    """The seeded register holds every agenda item with pending verdicts."""
    register = toml_register.load_register_file(
        REPOSITORY_ROOT / REGISTER_RELATIVE, REGISTER_RELATIVE
    )
    why = "every area verdict must stay pending until EP-M4"
    pending = all(
        verdict.owner_verdict is model.OwnerVerdict.PENDING
        for verdict in register.verdicts
    )
    assert pending, why
    areas = {verdict.area for verdict in register.verdicts}
    area_why = "the register must carry one verdict for each ratified area"
    assert areas == set(model.RATIFIED_AREAS), area_why
    assert register.decisions, "the register must declare its decisions"
    assert register.counterexamples, "the register must declare its counterexamples"
    assert register.probes, "the register must declare its probes"


@pytest.mark.parametrize(
    ("old", "new", "key"),
    [
        ("schema = 1", "schema = 2", "schema"),
        ("schema = 1", "schema = true", "schema"),
        ("schema = 1", "extra = 1\nschema = 1", ""),
        ("schema = 1", "schema = [", ""),
        ('id = "SCOPE-1"', "id = 7", "decisions.id"),
        (
            'id = "SCOPE-1", area = "scope"',
            'id = "SCOPE-1", area = "unknown"',
            "decisions.area",
        ),
        ('disposition = "amended"', 'disposition = "unknown"', "decisions.disposition"),
        ('role = "witness"', 'role = "unknown"', "probes.role"),
        ("stdout_prefix = false", "stdout_prefix = 1", "probes.expected.stdout_prefix"),
        (
            'script = "probes/main_module.py"',
            'script = "../escape.py"',
            "probes.script",
        ),
    ],
)
def test_the_loader_rejects_malformed_registers(old: str, new: str, key: str) -> None:
    """A malformed register names its relative path and dotted key."""
    text = FIXTURE_TEXT.replace(old, new, 1)
    with pytest.raises(ports.EvidenceFormatError) as raised:
        toml_register.load_register(text, FIXTURE_RELATIVE)
    why = f"{old!r} -> {new!r} must report key {key!r}"
    assert raised.value.path == FIXTURE_RELATIVE, why
    assert raised.value.key == key, why


def test_a_register_that_cannot_be_read_is_reported(tmp_path: pathlib.Path) -> None:
    """A directory in place of the register file is a read error."""
    path = tmp_path / "register.toml"
    path.mkdir()
    with pytest.raises(
        ports.EvidenceFormatError, match="cannot read register file"
    ) as raised:
        toml_register.load_register_file(path, FIXTURE_RELATIVE)
    assert raised.value.path == FIXTURE_RELATIVE, "path must remain relative"


def test_missing_decision_mentions_are_reported() -> None:
    """A decision id absent from all its documents is named."""
    register = fixture_register()
    documents = {
        document: ""
        for decision in register.decisions
        for document in decision.documents
    }
    missing = document_trace.missing_decision_mentions(register, documents)
    why = "every decision whose documents omit its id must be reported"
    assert missing == tuple(decision.id for decision in register.decisions), why


def test_missing_decision_mentions_are_limited_to_declared_documents() -> None:
    """An id in another document does not discharge a decision's own list."""
    register = fixture_register()
    documents = {
        "docs/other.md": "\n".join(decision.id for decision in register.decisions)
    }
    missing = document_trace.missing_decision_mentions(register, documents)
    expected = tuple(decision.id for decision in register.decisions)
    why = "undeclared documents must not count"
    assert missing == expected, why


def test_the_repository_register_uses_only_resolvable_citations() -> None:
    """Every cite: reference and roadmap task resolves in the repository."""
    register = toml_register.load_register_file(
        REPOSITORY_ROOT / REGISTER_RELATIVE, REGISTER_RELATIVE
    )
    citations = document_trace.collect_citations(REPOSITORY_ROOT)
    references = [
        reference
        for item in (*register.decisions, *register.counterexamples)
        for reference in item.evidence
        if reference.startswith("cite:")
    ]
    unresolved = sorted(
        reference
        for reference in references
        if reference.removeprefix("cite:") not in citations
    )
    assert not unresolved, f"unresolved citations: {unresolved}"


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="awaiting owner verdicts (EP-M4)",
)
def test_repository_register_is_ratified() -> None:
    """The seeded repository register must be ratified once owners accept."""
    register = toml_register.load_register_file(
        REPOSITORY_ROOT / REGISTER_RELATIVE, REGISTER_RELATIVE
    )
    runner = probe_runner.CorpusProbeRunner(
        process_runner.ProcessRunner(corpus_root=REPOSITORY_ROOT)
    )
    evidence = repository_evidence.repository_evidence(
        REPOSITORY_ROOT, register, runner
    )
    report = policy.audit_register(register, evidence)
    message = f"the repository register must be ratified, got {report.verdict}"
    assert report.verdict is model.RatificationVerdict.RATIFIED, message
    assert not report.findings, f"unexpected findings: {report.findings}"
