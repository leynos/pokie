"""Register completeness checks (INV-REG-1) over loaded register values.

They read loaded values only, so adapters supply every resolvable identifier.
"""

import re
import typing as typ

from contract_ratification import model

if typ.TYPE_CHECKING:  # pragma: no cover - type-checking imports only.
    import collections.abc as cabc

_DECISION_ID = re.compile(r"^[A-Z]+-[1-9][0-9]*$")
_REF_KIND = re.compile(r"^(probe|test|case|obs|cite):(.*)$")


def finding(kind: model.FindingKind, subject: str, message: str) -> model.Finding:
    """Build one finding.

    Returns
    -------
    model.Finding
    """
    return model.Finding(kind, subject, message)


def _duplicates(values: cabc.Iterable[str]) -> tuple[str, ...]:
    """Return repeated values in sorted order.

    Returns
    -------
    tuple[str, ...]
    """
    counts: dict[str, int] = {}
    for value in values:
        counts[value] = counts.get(value, 0) + 1
    return tuple(sorted(value for value, count in counts.items() if count > 1))


def _duplicate_structure_findings(
    identifiers: cabc.Iterable[str], message: str
) -> list[model.Finding]:
    """Report each repeated identifier once as a structure finding.

    Returns
    -------
    list[model.Finding]
    """
    return [
        finding(model.FindingKind.STRUCTURE, duplicate, message)
        for duplicate in _duplicates(identifiers)
    ]


def _valid_decision_id(decision: model.Decision) -> bool:
    """Return whether a decision identifier matches its area prefix and number.

    Returns
    -------
    bool
    """
    prefix = decision.area.prefix
    return bool(_DECISION_ID.fullmatch(decision.id)) and decision.id.startswith(
        f"{prefix}-"
    )


def _verdict_findings(register: model.Register) -> list[model.Finding]:
    """Check that exactly the five ratified areas each have one verdict.

    Returns
    -------
    list[model.Finding]
    """
    counts: dict[model.ContractArea, int] = {}
    for verdict in register.verdicts:
        counts[verdict.area] = counts.get(verdict.area, 0) + 1
    found = [
        finding(model.FindingKind.STRUCTURE, verdict.area.value, "verdict for no area")
        for verdict in register.verdicts
        if verdict.area not in model.RATIFIED_AREAS
    ]
    for area in model.RATIFIED_AREAS:
        count = counts.get(area, 0)
        if count == 0:
            found.append(
                finding(model.FindingKind.STRUCTURE, area.value, "missing verdict")
            )
        if count > 1:
            found.append(
                finding(model.FindingKind.STRUCTURE, area.value, "duplicate verdict")
            )
    return found


def _decision_structure(register: model.Register) -> list[model.Finding]:
    """Check area coverage, unique decision identifiers, and their spelling.

    Returns
    -------
    list[model.Finding]
    """
    found = [
        finding(model.FindingKind.STRUCTURE, area.value, "area has no decision")
        for area in model.RATIFIED_AREAS
        if not any(decision.area is area for decision in register.decisions)
    ]
    found.extend(
        _duplicate_structure_findings(
            (decision.id for decision in register.decisions),
            "duplicate decision identifier",
        )
    )
    found.extend(
        finding(
            model.FindingKind.STRUCTURE,
            decision.id,
            f"decision identifier does not match area {decision.area.value}",
        )
        for decision in register.decisions
        if not _valid_decision_id(decision)
    )
    return found


def _cite_only(evidence: cabc.Sequence[str]) -> bool:
    """Return whether evidence is non-empty and made only of citations.

    Returns
    -------
    bool
    """
    return bool(evidence) and all(item.startswith("cite:") for item in evidence)


def _unknown_citation_findings(
    register: model.Register, known: frozenset[str]
) -> list[model.Finding]:
    """Report decisions citing counterexample identifiers not declared.

    Returns
    -------
    list[model.Finding]
    """
    return [
        finding(
            model.FindingKind.EVIDENCE,
            decision.id,
            f"cites unknown counterexample {cid}",
        )
        for decision in register.decisions
        for cid in decision.counterexamples
        if cid not in known
    ]


def _amendment_coverage_findings(
    register: model.Register,
) -> list[model.Finding]:
    """Report amended decisions that cite no counterexample.

    Returns
    -------
    list[model.Finding]
    """
    return [
        finding(
            model.FindingKind.EVIDENCE,
            decision.id,
            "amended decision cites no counterexample",
        )
        for decision in register.decisions
        if decision.disposition is model.Disposition.AMENDED
        and not decision.counterexamples
    ]


def _uncited_counterexample_findings(
    register: model.Register, cited: frozenset[str]
) -> list[model.Finding]:
    """Report counterexamples that no decision cites.

    Returns
    -------
    list[model.Finding]
    """
    return [
        finding(
            model.FindingKind.EVIDENCE,
            item.id,
            "counterexample is cited by no decision",
        )
        for item in register.counterexamples
        if item.id not in cited
    ]


def _counterexample_relation_findings(
    register: model.Register,
) -> list[model.Finding]:
    """Check counterexample citations, uniqueness, and amendment coverage.

    Returns
    -------
    list[model.Finding]
    """
    cited = frozenset(
        cid for decision in register.decisions for cid in decision.counterexamples
    )
    known = frozenset(item.id for item in register.counterexamples)
    return [
        *_duplicate_structure_findings(
            (item.id for item in register.counterexamples),
            "duplicate counterexample",
        ),
        *_unknown_citation_findings(register, known),
        *_amendment_coverage_findings(register),
        *_uncited_counterexample_findings(register, cited),
    ]


def _counterexample_effect_findings(
    register: model.Register,
) -> list[model.Finding]:
    """Check counterexample evidence presence, cite-only effects, and falsification.

    Returns
    -------
    list[model.Finding]
    """
    found = [
        finding(model.FindingKind.EVIDENCE, item.id, "counterexample has no evidence")
        for item in register.counterexamples
        if not item.evidence
    ]
    found.extend(
        finding(
            model.FindingKind.EVIDENCE,
            item.id,
            "cite-only counterexample must uphold or clarify",
        )
        for item in register.counterexamples
        if _cite_only(item.evidence)
        and item.effect not in {model.Effect.UPHOLDS, model.Effect.CLARIFIES}
    )
    found.extend(
        finding(
            model.FindingKind.FALSIFICATION,
            item.id,
            "counterexample falsifies its contract",
        )
        for item in register.counterexamples
        if item.effect is model.Effect.FALSIFIES
    )
    return found


def _is_resolved(
    reference: str,
    probe_ids: frozenset[str],
    evidence: model.EvidenceIndex,
) -> bool:
    """Return whether one evidence reference names a known target.

    Returns
    -------
    bool
    """
    match = _REF_KIND.fullmatch(reference)
    if match is None:
        return False
    kind, target = match.groups()
    match kind:
        case "probe":
            return target in probe_ids
        case "test":
            return target in evidence.tests
        case "case":
            return target in evidence.cases
        case "obs":
            return target in evidence.observations
        case _:
            return target in evidence.citations


def _reference_findings(
    owner: str,
    references: cabc.Iterable[str],
    probe_ids: frozenset[str],
    evidence: model.EvidenceIndex,
) -> list[model.Finding]:
    """Return one finding per reference that does not resolve.

    Returns
    -------
    list[model.Finding]
    """
    return [
        finding(
            model.FindingKind.EVIDENCE,
            reference,
            f"unresolved evidence reference in {owner}",
        )
        for reference in references
        if not _is_resolved(reference, probe_ids, evidence)
    ]


def _decision_evidence_findings(
    register: model.Register,
    probe_ids: frozenset[str],
    evidence: model.EvidenceIndex,
) -> list[model.Finding]:
    """Check decision evidence, references, and discharged roadmap tasks.

    Returns
    -------
    list[model.Finding]
    """
    found: list[model.Finding] = []
    for decision in register.decisions:
        if not decision.evidence:
            found.append(
                finding(
                    model.FindingKind.EVIDENCE, decision.id, "decision has no evidence"
                )
            )
        found.extend(
            _reference_findings(decision.id, decision.evidence, probe_ids, evidence)
        )
        found.extend(
            finding(
                model.FindingKind.EVIDENCE,
                task,
                f"unknown roadmap task in discharged_by of {decision.id}",
            )
            for task in decision.discharged_by
            if task not in evidence.task_ids
        )
    return found


def _evidence_findings(
    register: model.Register, evidence: model.EvidenceIndex
) -> list[model.Finding]:
    """Resolve every decision and counterexample evidence reference.

    Returns
    -------
    list[model.Finding]
    """
    probe_ids = frozenset(probe.id for probe in register.probes)
    found = _decision_evidence_findings(register, probe_ids, evidence)
    for item in register.counterexamples:
        found.extend(_reference_findings(item.id, item.evidence, probe_ids, evidence))
    return found


def completeness_findings(
    register: model.Register, evidence: model.EvidenceIndex
) -> list[model.Finding]:
    """Return every INV-REG-1 finding for one register and evidence index.

    Parameters
    ----------
    register : model.Register
        The loaded register.
    evidence : model.EvidenceIndex
        Every resolvable identifier an adapter collected.

    Returns
    -------
    list[model.Finding]
    """
    return [
        *_verdict_findings(register),
        *_decision_structure(register),
        *_duplicate_structure_findings(
            (probe.id for probe in register.probes),
            "duplicate probe identifier",
        ),
        *_counterexample_relation_findings(register),
        *_counterexample_effect_findings(register),
        *_evidence_findings(register, evidence),
    ]
