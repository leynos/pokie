"""Property tests for register audits and seeded defects (INV-REG-1)."""

import pathlib

import hypothesis as hyp
from contract_ratification import model, policy
from contract_ratification.adapters import toml_register
from hypothesis import strategies as st
from test_contract_ratification_policy import (
    expected_verdict,
    fixture_register,
    stub_evidence,
)

FIXTURE_RELATIVE = pathlib.PurePosixPath("tests/data/ratified_register.toml")
"""The fixture register's path relative to the checkout root."""

_TEST_IDS = (
    "tests/test_contract_scope.py::test_one_unit_keeps_all_annotations",
    ("tests/test_contract_binding.py::test_binding_transaction_preserves_prior_state"),
)
"""Contract test node ids the generated evidence index resolves."""

_CITATIONS = (
    "docs/pokie-design.md#43-control-transfer",
    "docs/pokie-design.md#31-program-structure",
)
"""Markdown citation targets the generated evidence index resolves."""

_TASK_IDS = ("2.1.1", "2.1.2", "2.1.3", "2.2.1", "2.2.2", "3.2.1")
"""Roadmap task ids the generated decisions may discharge."""

_ACCEPTED_VERDICTS = frozenset({
    model.OwnerVerdict.ACCEPTED,
    model.OwnerVerdict.SUPERSEDED,
})
"""Owner verdicts that satisfy the owner gate."""

_DEFECT_NAMES = (
    "owner-verdict-pending",
    "owner-verdict-rejected",
    "missing-verdict",
    "duplicate-verdict",
    "verdict-for-no-area",
    "area-with-no-decision",
    "duplicate-decision-id",
    "decision-id-mismatch",
    "amended-without-counterexample",
    "unknown-counterexample",
    "uncited-counterexample",
    "duplicate-counterexample",
    "counterexample-without-evidence",
    "cite-only-counterexample-amends",
    "falsifying-counterexample",
    "decision-without-evidence",
    "unresolved-decision-reference",
    "unresolved-counterexample-reference",
    "unresolved-reference-without-kind",
    "unknown-roadmap-task",
    "probe-without-outcome",
    "axiom-outcome-differs",
    "witness-outcome-differs",
    "control-pairs-without-witness",
    "witness-without-control",
    "vacuous-control",
)
"""Every non-clean row in the seeded-defect table."""


def _probe_pair(index: int) -> tuple[model.Probe, model.Probe]:
    """Return one distinct witness and control probe pair.

    Returns
    -------
    tuple[model.Probe, model.Probe]
    """
    script = "probes/main_module.py"
    witness = model.Probe(
        id=f"PRB-W-{index}",
        role=model.ProbeRole.WITNESS,
        script=script,
        args=("registered",),
        stdin="",
        expected_stdout=f"witness {index}\n",
        expected_stdout_prefix=False,
        expected_status=0,
        pairs_with="",
    )
    control = model.Probe(
        id=f"PRB-C-{index}",
        role=model.ProbeRole.CONTROL,
        script=script,
        args=("dict",),
        stdin="",
        expected_stdout=f"control {index}\n",
        expected_stdout_prefix=False,
        expected_status=0,
        pairs_with=witness.id,
    )
    return witness, control


def _generated_probes(draw: st.DrawFn) -> list[model.Probe]:
    """Generate one or two witness and control probe pairs.

    Returns
    -------
    list[model.Probe]
    """
    probe_count = draw(st.integers(min_value=1, max_value=2))
    return [
        probe for index in range(1, probe_count + 1) for probe in _probe_pair(index)
    ]


def _generated_verdicts(draw: st.DrawFn) -> tuple[model.AreaVerdict, ...]:
    """Generate an accepting owner verdict for every ratified area.

    Returns
    -------
    tuple[model.AreaVerdict, ...]
    """
    return tuple(
        model.AreaVerdict(
            area=area,
            owner_verdict=draw(st.sampled_from(sorted(_ACCEPTED_VERDICTS))),
            decided_on="2026-12-17",
            decided_in="https://example.invalid/generated",
            exceptions=(),
        )
        for area in model.RATIFIED_AREAS
    )


def _random_refs(draw: st.DrawFn, refs: list[str]) -> tuple[str, ...]:
    """Draw one or two distinct resolvable evidence references.

    Returns
    -------
    tuple[str, ...]
    """
    return tuple(
        draw(
            st.lists(
                st.sampled_from(refs),
                min_size=1,
                max_size=2,
                unique=True,
            )
        )
    )


def _generated_decision(
    draw: st.DrawFn,
    area: model.ContractArea,
    number: int,
    refs: list[str],
) -> tuple[model.Counterexample, model.Decision]:
    """Generate one counterexample and the decision that cites it.

    Returns
    -------
    tuple[model.Counterexample, model.Decision]
    """
    counterexample_id = f"CX-{area.value}-{number}"
    cx_evidence = _random_refs(draw, refs)
    effects = (
        (model.Effect.UPHOLDS, model.Effect.CLARIFIES)
        if all(item.startswith("cite:") for item in cx_evidence)
        else (
            model.Effect.UPHOLDS,
            model.Effect.CLARIFIES,
            model.Effect.AMENDS,
        )
    )
    counterexample = model.Counterexample(
        id=counterexample_id,
        area=area,
        summary="Generated counterexample.",
        effect=draw(st.sampled_from(effects)),
        evidence=cx_evidence,
    )
    decision = model.Decision(
        id=f"{area.prefix}-{number}",
        area=area,
        rule=f"Generated rule {number}.",
        disposition=draw(st.sampled_from(tuple(model.Disposition))),
        proposal="Generated proposal",
        documents=("docs/pokie-design.md",),
        counterexamples=(counterexample_id,),
        evidence=_random_refs(draw, refs),
        discharged_by=tuple(
            draw(
                st.lists(
                    st.sampled_from(_TASK_IDS),
                    max_size=2,
                    unique=True,
                )
            )
        ),
    )
    return counterexample, decision


def _generated_decisions(
    draw: st.DrawFn, refs: list[str]
) -> tuple[tuple[model.Decision, ...], tuple[model.Counterexample, ...]]:
    """Generate decisions and cited counterexamples for every area.

    Returns
    -------
    tuple[tuple[model.Decision, ...], tuple[model.Counterexample, ...]]
    """
    decisions: list[model.Decision] = []
    counterexamples: list[model.Counterexample] = []
    for area in model.RATIFIED_AREAS:
        count = draw(st.integers(min_value=1, max_value=2))
        for number in range(1, count + 1):
            counterexample, decision = _generated_decision(draw, area, number, refs)
            counterexamples.append(counterexample)
            decisions.append(decision)
    return tuple(decisions), tuple(counterexamples)


@st.composite
def valid_register_and_evidence(
    draw: st.DrawFn,
) -> tuple[model.Register, model.EvidenceIndex]:
    """Generate a register and evidence index that satisfy INV-REG-1.

    Returns
    -------
    tuple[model.Register, model.EvidenceIndex]
    """
    probes = _generated_probes(draw)
    refs = [
        *(f"probe:{probe.id}" for probe in probes),
        *(f"test:{test_id}" for test_id in _TEST_IDS),
        "case:sample/row",
        "obs:OBS-08",
        *(f"cite:{citation}" for citation in _CITATIONS),
    ]
    verdicts = _generated_verdicts(draw)
    decisions, counterexamples = _generated_decisions(draw, refs)
    outcomes = {
        probe.id: model.ProbeOutcome(
            stdout=probe.expected_stdout,
            exit_status=probe.expected_status,
        )
        for probe in probes
    }
    return (
        model.Register(
            verdicts=verdicts,
            decisions=decisions,
            counterexamples=counterexamples,
            probes=tuple(probes),
        ),
        model.EvidenceIndex(
            probe_outcomes=outcomes,
            cases=frozenset({"sample/row"}),
            observations=frozenset({"OBS-08"}),
            tests=frozenset(_TEST_IDS),
            citations=frozenset(_CITATIONS),
            task_ids=frozenset(_TASK_IDS),
        ),
    )


def _oracle_verdict(
    register: model.Register, report: model.RatificationReport
) -> model.RatificationVerdict:
    """Derive the expected verdict independently of policy helpers.

    Returns
    -------
    model.RatificationVerdict
    """
    kinds = {item.kind for item in report.findings}
    accepted = {
        verdict.area
        for verdict in register.verdicts
        if verdict.area in model.RATIFIED_AREAS
        and verdict.owner_verdict in _ACCEPTED_VERDICTS
    }
    conditions = (
        model.FindingKind.FALSIFICATION in kinds,
        bool(kinds & {model.FindingKind.STRUCTURE, model.FindingKind.EVIDENCE}),
        model.FindingKind.OWNER in kinds,
        all(area in accepted for area in model.RATIFIED_AREAS),
    )
    return model.RatificationVerdict(expected_verdict(conditions))


@hyp.given(case=valid_register_and_evidence())
def test_generated_valid_registers_audit_clean(
    case: tuple[model.Register, model.EvidenceIndex],
) -> None:
    """A generated register satisfying INV-REG-1 has no findings."""
    register, evidence = case
    report = policy.audit_register(register, evidence)
    why = f"generated clean register produced findings: {report.findings}"
    assert not report.findings, why
    assert report.verdict is model.RatificationVerdict.RATIFIED, why
    agreed = _oracle_verdict(register, report)
    assert report.verdict is agreed, why


def _apply_rows(fixture_text: str, rows: list[dict[str, str]]) -> str | None:
    """Apply seeded mutations in table order, or return ``None`` on conflict.

    Returns
    -------
    str | None
    """
    text = fixture_text
    for row in rows:
        if text.count(row["old"]) != 1:
            return None
        text = text.replace(row["old"], row["new"], 1)
    return text


@hyp.given(names=st.frozensets(st.sampled_from(_DEFECT_NAMES), min_size=1, max_size=4))
@hyp.example(names=frozenset({"owner-verdict-pending"}))
@hyp.example(names=frozenset({"missing-verdict"}))
@hyp.example(names=frozenset({"decision-without-evidence"}))
@hyp.example(names=frozenset({"falsifying-counterexample"}))
def test_seeded_defects_yield_expected_findings(
    ratified_register_text: str,
    register_defect_rows: list[dict[str, str]],
    names: frozenset[str],
) -> None:
    """Any conflict-free combination of seeded defects yields its findings."""
    assert {row["name"] for row in register_defect_rows} == set(_DEFECT_NAMES), (
        "the seeded-defect table must match the property names"
    )
    selected = [row for row in register_defect_rows if row["name"] in names]
    text = _apply_rows(ratified_register_text, selected)
    hyp.assume(text is not None)
    assert text is not None, "conflicting seeded defects are filtered out"
    register = toml_register.load_register(text, FIXTURE_RELATIVE)
    report = policy.audit_register(
        register, stub_evidence(fixture_register(ratified_register_text))
    )
    expected = sorted({(row["kind"], row["subject"]) for row in selected})
    found = sorted((finding.kind.value, finding.subject) for finding in report.findings)
    why = f"defects {sorted(names)} produced {report.findings}"
    assert found == expected, why
    agreed = _oracle_verdict(register, report)
    assert report.verdict is agreed, why
