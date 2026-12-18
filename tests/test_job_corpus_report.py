"""Snapshot tests for the stable audit report text.

Obligation INV-REPORT-1 owns this module. The snapshots capture the public
report boundary, while semantic assertions pin the finding count and kinds.
"""

import typing as typ

from job_corpus import findings, report

if typ.TYPE_CHECKING:
    from syrupy.assertion import SnapshotAssertion


def all_kinds_report() -> findings.AuditReport:
    """Return a report holding one finding of every kind.

    Returns
    -------
    findings.AuditReport
        The multivariant report rendered by the snapshot test.
    """
    entries = tuple(
        findings.Finding(kind, f"subject-{kind}", f"diagnostic for {kind}")
        for kind in findings.FindingKind
    )
    return findings.AuditReport(entries, findings.Verdict.REVISE_CONTRACTS)


def test_report_renders_every_finding_kind(snapshot: SnapshotAssertion) -> None:
    """Every finding kind appears in stable kind/subject order."""
    audit = all_kinds_report()
    rendered = report.render_report(audit)
    assert len(audit.findings) == len(findings.FindingKind), "one finding per kind"
    assert isinstance(rendered, str), "the report must be text"
    lines = rendered.splitlines()
    expected_header = [
        "verdict: revise-contracts",
        f"findings: {len(findings.FindingKind)}",
    ]
    assert lines[:2] == expected_header, "the report names verdict and count"
    expected = [
        f"[{finding.kind}] {finding.subject}: {finding.message}"
        for finding in sorted(
            audit.findings,
            key=lambda finding: (str(finding.kind), finding.subject, finding.message),
        )
    ]
    assert lines[2:] == expected, "every finding must render in stable order"
    assert rendered == snapshot, "the report must match its snapshot"


def test_report_renders_a_clean_verdict(snapshot: SnapshotAssertion) -> None:
    """A clean report names the verdict and zero findings."""
    audit = findings.AuditReport((), findings.Verdict.PROCEED)
    rendered = report.render_report(audit)
    assert not audit.findings, "a clean report has no findings"
    expected = ["verdict: proceed", "findings: 0"]
    assert rendered.splitlines() == expected, "a clean report names proceed and zero"
    assert rendered == snapshot, "the report must match its snapshot"
