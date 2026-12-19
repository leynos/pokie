"""Compare observable outcomes without consulting files or running programs."""

from job_corpus import findings, model


def compare_outcome(
    expected: model.ExpectedOutcome,
    observed: model.ObservedOutcome,
    comparison: model.Comparison = model.Comparison.EXACT,
) -> bool:
    r"""Return whether stdout and status agree; a timeout never agrees.

    Parameters
    ----------
    expected : model.ExpectedOutcome
        The specified stdout, exit status, and failure category.
    observed : model.ObservedOutcome
        The captured output, exit status, and timeout flag.
    comparison : model.Comparison
        The permitted stdout ordering relaxation.

    Returns
    -------
    bool
    """
    if observed.timed_out or observed.exit_status != expected.exit_status:
        return False
    if comparison is model.Comparison.SORTED_LINES:
        return observed.stdout.endswith(b"\n") == expected.stdout.endswith(
            b"\n"
        ) and sorted(observed.stdout.split(b"\n")) == sorted(
            expected.stdout.split(b"\n")
        )
    return observed.stdout == expected.stdout


def declared_divergence(
    implementation: model.ScriptImplementation, case: model.JobCase
) -> model.Divergence | None:
    """Return the implementation's declaration for ``case``, if any.

    Parameters
    ----------
    implementation : model.ScriptImplementation
        The executable implementation and its divergence declarations.
    case : model.JobCase
        The input case to look up.

    Returns
    -------
    model.Divergence | None
        The matching declaration, or ``None`` when the case is not declared.
    """
    return next(
        (item for item in implementation.divergences if item.case_id == case.case_id),
        None,
    )


def _divergence_matches(
    divergence: model.Divergence,
    observed: model.ObservedOutcome,
    comparison: model.Comparison,
) -> bool:
    """Return whether ``observed`` matches a declaration's expected outcome.

    Parameters
    ----------
    divergence : model.Divergence
        The declared alternative outcome.
    observed : model.ObservedOutcome
        The captured output, exit status, and timeout flag.
    comparison : model.Comparison
        The permitted stdout ordering relaxation.

    Returns
    -------
    bool
    """
    expected = model.ExpectedOutcome(
        divergence.stdout, divergence.exit_status, model.Failure.NONE
    )
    return compare_outcome(expected, observed, comparison)


def evaluate_agreement(
    implementation: model.ScriptImplementation,
    case: model.JobCase,
    observed: model.ObservedOutcome,
) -> findings.Agreement:
    """Classify agreement and declarations; an obsolete or unrelated claim fails.

    A declaration must name the alternative outcome, so a crash or an
    unrelated difference is not accepted as a genuine divergence.

    Parameters
    ----------
    implementation : model.ScriptImplementation
        The executable implementation and its divergence declarations.
    case : model.JobCase
        The input case and specified outcome.
    observed : model.ObservedOutcome
        The captured output, exit status, and timeout flag.

    Returns
    -------
    findings.Agreement
        The agreement classification, including stale claims.
    """
    if observed.timed_out or observed.exit_status < 0:
        return findings.Agreement.UNEXPECTED_DIFFERENCE
    agrees = compare_outcome(case.expected, observed, implementation.comparison)
    declaration = declared_divergence(implementation, case)
    if declaration is None:
        return (
            findings.Agreement.AGREED
            if agrees
            else findings.Agreement.UNEXPECTED_DIFFERENCE
        )
    if agrees:
        return findings.Agreement.STALE_DIVERGENCE
    if _divergence_matches(declaration, observed, implementation.comparison):
        return findings.Agreement.DECLARED_DIVERGENCE
    return findings.Agreement.UNEXPECTED_DIFFERENCE
