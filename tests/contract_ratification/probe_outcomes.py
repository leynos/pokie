"""Probe outcome matching, declared skips, and observed pairing checks.

A register probe declares expected standard output, standard error, exit
status, and optional POSIX skip behaviour. This module compares those
declarations with observed outcomes and reports evidence defects; `policy.py`
combines the findings with completeness and owner verdicts.
"""

import re

from contract_ratification import model
from contract_ratification.completeness import finding

_COUNT_DIGITS = re.compile(r"([0-9]+)\n")
"""A newline-terminated ASCII decimal count in a child-input control output."""

_OUTCOME_MISMATCH = "probe outcome differs from its expectation"
_SKIP_MISMATCH = "probe skip does not match its declared POSIX requirement"
_OBSERVED_EQUAL = "control observed outcome equals its witness outcome"


def _stdout_matches(probe: model.Probe, stdout: str) -> bool:
    """Return whether standard output satisfies the probe's expectation.

    Returns
    -------
    bool
    """
    if not stdout.startswith(probe.expected_stdout):
        return False
    remainder = stdout[len(probe.expected_stdout) :]
    if probe.expected_stdout_count_below is not None:
        match = _COUNT_DIGITS.fullmatch(remainder)
        if match is None:
            return False
        return int(match.group(1)) < probe.expected_stdout_count_below
    if probe.expected_stdout_prefix:
        return True
    return not remainder


def _stderr_matches(probe: model.Probe, stderr: str) -> bool:
    """Return whether standard error satisfies the probe's expectation.

    Returns
    -------
    bool
    """
    if probe.expected_stderr is None:
        return True
    if probe.expected_stderr_prefix:
        return stderr.startswith(probe.expected_stderr)
    return stderr == probe.expected_stderr


def outcome_matches(probe: model.Probe, outcome: model.ProbeOutcome) -> bool:
    """Return whether an observed outcome satisfies a probe's expectation.

    Returns
    -------
    bool
    """
    if outcome.timed_out:
        return False
    if outcome.exit_status != probe.expected_status:
        return False
    if not _stdout_matches(probe, outcome.stdout):
        return False
    return _stderr_matches(probe, outcome.stderr)


def is_declared_skip(probe: model.Probe, outcome: model.ProbeOutcome) -> bool:
    """Return whether an outcome is a declared non-POSIX skip for this probe.

    Returns
    -------
    bool
    """
    if probe.platform is not model.PlatformRequirement.POSIX:
        return False
    if not probe.skip_reason:
        return False
    return outcome.skipped_reason == probe.skip_reason


def _outcome_problem(
    probe: model.Probe, outcome: model.ProbeOutcome
) -> tuple[model.FindingKind, str] | None:
    """Return the finding kind and message for a mismatched probe outcome.

    Returns
    -------
    tuple[model.FindingKind, str] | None
        ``None`` when the outcome is a valid skip or satisfies the probe.
    """
    if outcome.skipped_reason:
        if is_declared_skip(probe, outcome):
            return None
        return model.FindingKind.EVIDENCE, _SKIP_MISMATCH
    if outcome_matches(probe, outcome):
        return None
    if probe.role is model.ProbeRole.WITNESS:
        return model.FindingKind.FALSIFICATION, _OUTCOME_MISMATCH
    return model.FindingKind.EVIDENCE, _OUTCOME_MISMATCH


def outcome_findings(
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
            continue
        problem = _outcome_problem(probe, outcome)
        if problem is not None:
            kind, message = problem
            found.append(finding(kind, probe.id, message))
    return found


def _observed_outcome(
    probe: model.Probe, evidence: model.EvidenceIndex
) -> model.ProbeOutcome | None:
    """Return the probe's observed non-skipped outcome, if present.

    Returns
    -------
    model.ProbeOutcome | None
    """
    outcome = evidence.probe_outcomes.get(probe.id)
    if outcome is None or outcome.skipped_reason:
        return None
    return outcome


def _observed_pair_finding(
    control: model.Probe,
    witness: model.Probe,
    evidence: model.EvidenceIndex,
) -> model.Finding | None:
    """Return a finding when a control's observed outcome equals its witness's.

    Returns
    -------
    model.Finding | None
        ``None`` when either outcome is absent or skipped, or they differ.
    """
    control_outcome = _observed_outcome(control, evidence)
    witness_outcome = _observed_outcome(witness, evidence)
    if control_outcome is None or witness_outcome is None:
        return None
    if control_outcome != witness_outcome:
        return None
    return finding(model.FindingKind.EVIDENCE, control.id, _OBSERVED_EQUAL)


def _control_pairs(
    register: model.Register,
) -> list[tuple[model.Probe, model.Probe]]:
    """Return declared control probes paired with their existing witnesses.

    Returns
    -------
    list[tuple[model.Probe, model.Probe]]
    """
    probes = {probe.id: probe for probe in register.probes}
    pairs: list[tuple[model.Probe, model.Probe]] = []
    for control in register.probes:
        witness = probes.get(control.pairs_with)
        if control.role is model.ProbeRole.CONTROL and witness is not None:
            pairs.append((control, witness))
    return pairs


def observed_pairing_findings(
    register: model.Register, evidence: model.EvidenceIndex
) -> list[model.Finding]:
    """Report observed control outcomes that equal their witness's outcome.

    Distinct expectations are not enough when prefix or range matching can
    accept the same observed output for both probes; this check rejects such a
    vacuous pair directly.

    Returns
    -------
    list[model.Finding]
    """
    found: list[model.Finding] = []
    for control, witness in _control_pairs(register):
        observed = _observed_pair_finding(control, witness, evidence)
        if observed is not None:
            found.append(observed)
    return found
