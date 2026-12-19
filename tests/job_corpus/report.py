"""Render audit findings into a stable, corpus-relative text report.

The renderer is pure domain code: it formats loaded values without reading a
document or starting a program. Environment details such as the host awk
version belong in assertion messages, never in this output.
"""

import typing as typ

if typ.TYPE_CHECKING:
    from job_corpus import findings


def _sort_key(finding: findings.Finding) -> tuple[str, str, str]:
    """Return the stable ordering key for one finding.

    Parameters
    ----------
    finding : findings.Finding
        The finding to place.

    Returns
    -------
    tuple[str, str, str]
        Its kind, corpus-relative subject, and diagnostic message.
    """
    return finding.kind, finding.subject, finding.message


def _format_finding(finding: findings.Finding) -> str:
    """Render one finding as a single corpus-relative report line.

    Parameters
    ----------
    finding : findings.Finding
        The finding to render.

    Returns
    -------
    str
        The kind, subject, and message on one line.
    """
    return f"[{finding.kind}] {finding.subject}: {finding.message}"


def render_report(report: findings.AuditReport) -> str:
    r"""Render an audit report with its verdict, count, and ordered findings.

    Parameters
    ----------
    report : findings.AuditReport
        The audit result to render.

    Returns
    -------
    str
        A newline-terminated report. The first two lines give the verdict and
        finding count, followed by one line per finding in stable
        kind/subject/message order.

    Examples
    --------
    >>> from job_corpus import findings
    >>> report = findings.AuditReport((), findings.Verdict.PROCEED)
    >>> render_report(report)
    'verdict: proceed\nfindings: 0\n'
    """
    lines = [f"verdict: {report.verdict}", f"findings: {len(report.findings)}"]
    lines.extend(
        _format_finding(finding) for finding in sorted(report.findings, key=_sort_key)
    )
    return "\n".join(lines) + "\n"
