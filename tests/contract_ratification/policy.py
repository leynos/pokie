"""Probe outcomes, owner verdicts, and verdict precedence.

Completeness checks live in `contract_ratification.completeness`; this module
adds observed probe outcomes, witness/control pairing, and owner verdicts.
"""

import typing as typ

from contract_ratification import model
from contract_ratification.completeness import completeness_findings, finding

if typ.TYPE_CHECKING:  # pragma: no cover - type-checking imports only.
    import collections.abc as cabc


def _expectation(probe: model.Probe) -> tuple[str, bool, int]:
    """Return the observable outcome a probe expects.

    Returns
    -------
    tuple[str, bool, int]
    """
    return (probe.expected_stdout, probe.expected_stdout_prefix, probe.expected_status)


def _outcome_matches(probe: model.Probe, outcome: model.ProbeOutcome) -> bool:
    """Return whether an observed outcome satisfies a probe's expectation.

    Returns
    -------
    bool
    """
    if outcome.timed_out or outcome.exit_status != probe.expected_status:
        return False
    if probe.expected_stdout_prefix:
        return outcome.stdout.startswith(probe.expected_stdout)
    return outcome.stdout == probe.expected_stdout


def _outcome_findings(
    register: model.Register, evidence: model.EvidenceIndex
) -> list[model.Finding]:
    """Compare every declared probe with its observed outcome.

    Returns
    -------
    list[model.Finding]
    """
    found: list[model.Finding] = []
    for probe in register.probes:
        outcome = evidence.probe_outcomes.get(probe.id)
        if outcome is None:
            found.append(
                finding(
                    model.FindingKind.EVIDENCE,
                    probe.id,
                    "probe has no observed outcome",
                )
            )
        elif not _outcome_matches(probe, outcome):
            kind = (
                model.FindingKind.FALSIFICATION
                if probe.role is model.ProbeRole.WITNESS
                else model.FindingKind.EVIDENCE
            )
            found.append(
                finding(kind, probe.id, "probe outcome differs from its expectation")
            )
    return found


def _control_pairing_findings(
    controls: cabc.Sequence[model.Probe], witness_ids: frozenset[str]
) -> list[model.Finding]:
    """Report controls that oppose no declared witness.

    Returns
    -------
    list[model.Finding]
    """
    return [
        finding(
            model.FindingKind.EVIDENCE,
            control.id,
            "control pairs with no declared witness",
        )
        for control in controls
        if control.pairs_with not in witness_ids
    ]


def _witness_pairing_findings(
    register: model.Register,
    controls: cabc.Sequence[model.Probe],
    witness_ids: frozenset[str],
) -> list[model.Finding]:
    """Report witnesses without a control, or controls matching their witness.

    Returns
    -------
    list[model.Finding]
    """
    found: list[model.Finding] = []
    for witness in register.probes:
        if witness.id not in witness_ids:
            continue
        paired = [control for control in controls if control.pairs_with == witness.id]
        if not paired:
            found.append(
                finding(
                    model.FindingKind.EVIDENCE,
                    witness.id,
                    "witness has no control probe",
                )
            )
        found.extend(
            finding(
                model.FindingKind.EVIDENCE,
                control.id,
                "control expects the same outcome as its witness",
            )
            for control in paired
            if _expectation(control) == _expectation(witness)
        )
    return found


def _pairing_findings(register: model.Register) -> list[model.Finding]:
    """Check that every witness has a control expecting a different outcome.

    Returns
    -------
    list[model.Finding]
    """
    witnesses = frozenset(
        probe.id for probe in register.probes if probe.role is model.ProbeRole.WITNESS
    )
    controls = [
        probe for probe in register.probes if probe.role is model.ProbeRole.CONTROL
    ]
    return [
        *_control_pairing_findings(controls, witnesses),
        *_witness_pairing_findings(register, controls, witnesses),
    ]


def _owner_findings(register: model.Register) -> tuple[list[model.Finding], bool]:
    """Report areas whose verdict is not accepted or superseded.

    Returns
    -------
    tuple[list[model.Finding], bool]
        The owner findings, and whether every ratified area is accepted.
    """
    accepted = {
        verdict.area
        for verdict in register.verdicts
        if verdict.area in model.RATIFIED_AREAS
        and verdict.owner_verdict
        in {model.OwnerVerdict.ACCEPTED, model.OwnerVerdict.SUPERSEDED}
    }
    found = [
        finding(
            model.FindingKind.OWNER,
            verdict.area.value,
            f"owner verdict is {verdict.owner_verdict.value}",
        )
        for verdict in register.verdicts
        if verdict.area in model.RATIFIED_AREAS and verdict.area not in accepted
    ]
    return found, all(area in accepted for area in model.RATIFIED_AREAS)


def derive_verdict(conditions: model.VerdictConditions) -> model.RatificationVerdict:
    """Return the verdict for four precedence conditions.

    The first of `revise-contracts`, `revise-evidence`, `pending-owner`, and
    `ratified` whose condition holds wins; an unaccepted register with no
    owner finding is still `pending-owner`.

    Parameters
    ----------
    conditions : model.VerdictConditions
        The four boolean conditions.

    Returns
    -------
    model.RatificationVerdict

    Examples
    --------
    >>> derive_verdict(model.VerdictConditions(False, False, False, True)).value
    'ratified'
    >>> derive_verdict(model.VerdictConditions(True, True, False, False)).value
    'revise-contracts'
    """
    if conditions.has_falsification:
        return model.RatificationVerdict.REVISE_CONTRACTS
    if conditions.has_evidence_defect:
        return model.RatificationVerdict.REVISE_EVIDENCE
    if conditions.has_pending_owner or not conditions.is_accepted:
        return model.RatificationVerdict.PENDING_OWNER
    return model.RatificationVerdict.RATIFIED


def _merge_findings(
    findings: cabc.Iterable[model.Finding],
) -> tuple[model.Finding, ...]:
    """Collapse findings by kind and subject, keeping every diagnostic.

    Returns
    -------
    tuple[model.Finding, ...]
    """
    grouped: dict[tuple[model.FindingKind, str], set[str]] = {}
    for item in findings:
        grouped.setdefault((item.kind, item.subject), set()).add(item.message)
    return tuple(
        model.Finding(kind, subject, "; ".join(sorted(messages)))
        for (kind, subject), messages in sorted(
            grouped.items(), key=lambda pair: (pair[0][0].value, pair[0][1])
        )
    )


def conditions_for(
    findings: cabc.Iterable[model.Finding], *, is_accepted: bool
) -> model.VerdictConditions:
    """Return the verdict conditions implied by findings and acceptance.

    Parameters
    ----------
    findings : collections.abc.Iterable[model.Finding]
        The audit findings.
    is_accepted : bool
        Whether every ratified area has an accepted owner verdict.

    Returns
    -------
    model.VerdictConditions
        The four precedence conditions.
    """
    kinds = {item.kind for item in findings}
    return model.VerdictConditions(
        has_falsification=model.FindingKind.FALSIFICATION in kinds,
        has_evidence_defect=bool(
            kinds & {model.FindingKind.STRUCTURE, model.FindingKind.EVIDENCE}
        ),
        has_pending_owner=model.FindingKind.OWNER in kinds,
        is_accepted=is_accepted,
    )


def audit_register(
    register: model.Register, evidence: model.EvidenceIndex
) -> model.RatificationReport:
    """Audit a register against its evidence index.

    Parameters
    ----------
    register : model.Register
        The loaded register.
    evidence : model.EvidenceIndex
        Every resolvable identifier and observed probe outcome.

    Returns
    -------
    model.RatificationReport
        Deterministically sorted findings and the verdict they imply.
    """
    owner, is_accepted = _owner_findings(register)
    findings = _merge_findings([
        *completeness_findings(register, evidence),
        *_outcome_findings(register, evidence),
        *_pairing_findings(register),
        *owner,
    ])
    conditions = conditions_for(findings, is_accepted=is_accepted)
    return model.RatificationReport(derive_verdict(conditions), findings)
