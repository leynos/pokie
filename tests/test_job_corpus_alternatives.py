"""End-to-end tests that run the corpus against its expected outcomes.

Every parameter comes from the committed corpus rather than from this module,
so a job's outcome is specified once, in `job.toml`, and this module only
reports what actually happened.
"""

import collections
import dataclasses
import pathlib
import re

import hypothesis as hyp
import pytest
from hypothesis import strategies as st
from job_corpus import comparison, findings, model
from job_corpus.adapters import process_runner, toml_jobs
from steps.job_corpus_policy import skip_without_awk
from steps.job_corpus_support import implementation_of

CORPUS_ROOT = pathlib.Path(__file__).resolve().parent / "job_corpus"

JOBS = toml_jobs.load_jobs(CORPUS_ROOT)

_SCRIPTS = [
    (job, case, implementation)
    for job in JOBS
    for case in job.cases
    for implementation in job.alternatives
    if isinstance(implementation, model.ScriptImplementation)
]

REFERENCE_RUNS = [
    pytest.param(job, case, implementation, id=f"{job.job_id}/{case.case_id}")
    for job, case, implementation in _SCRIPTS
    if implementation.kind is model.ScriptKind.REFERENCE
]

ALTERNATIVE_RUNS = [
    pytest.param(
        job,
        case,
        implementation,
        id=f"{job.job_id}/{case.case_id}/{implementation.kind}",
    )
    for job, case, implementation in _SCRIPTS
    if implementation.kind is not model.ScriptKind.REFERENCE
]

EXPECTED_CASE_COUNT = 35
"""Every case the corpus must hold across the 1.1.1 and 1.1.2 plans."""

EXPECTED_JOB_COUNT = 14
"""Every job the corpus must hold across the 1.1.1 and 1.1.2 plans."""

EXPECTED_CATEGORIES = {
    model.JobCategory.FILTERING,
    model.JobCategory.CAPTURE_VALIDATION,
    model.JobCategory.AGGREGATION,
}
"""Every category the corpus must cover."""

EXPECTED_CATEGORY_JOB_COUNTS = {
    model.JobCategory.FILTERING: 6,
    model.JobCategory.CAPTURE_VALIDATION: 4,
    model.JobCategory.AGGREGATION: 4,
}
"""The planned job count in each category."""

REQUIRED_TAGS = {
    model.CaseTag.EMPTY_INPUT,
    model.CaseTag.UNTERMINATED_FINAL_LINE,
    model.CaseTag.EMPTY_FIELD,
    model.CaseTag.OUT_OF_RANGE_FIELD,
    model.CaseTag.MALFORMED_RECORD,
    model.CaseTag.MULTIPLE_FILES,
    model.CaseTag.STDIN,
    model.CaseTag.EARLY_EXIT,
    model.CaseTag.NEXT_RECORD,
    model.CaseTag.MULTIPLE_RULES,
    model.CaseTag.INPUT_FAILURE,
    model.CaseTag.OPTIONAL_CAPTURE,
    model.CaseTag.GUARD_REJECTION,
    model.CaseTag.ADAPTER_REJECTION,
    model.CaseTag.BINDING_ISOLATION,
    model.CaseTag.PRESERVED_TEXT,
    model.CaseTag.UNICODE,
}
"""Every case tag the planned corpus must exercise."""

EXPECTED_DIVERGENCE_CASES = {
    ("filter-error-lines", "invalid-utf8"),
    ("filter-error-lines", "unicode-boundary"),
    ("filter-complete-rows", "float-spellings"),
    ("validate-user-records", "python-int-spellings"),
    ("validate-last-good-uid", "python-int-spellings"),
    ("validate-optional-unit", "unicode-unit"),
    ("aggregate-status-counts", "invalid-utf8"),
    ("aggregate-endpoint-latency", "float-spellings"),
}
"""The job/case pairs on which an executable alternative declares divergence."""

_LINE_SEPARATORS = "\n\r\x0b\x0c\x1c\x1d\x1e\x85\u2028\u2029"
"""Every Python line separator excluded from generated record text."""

_PRINTABLE = st.characters(
    blacklist_categories=("Cc", "Cs", "Zl", "Zp"),
    blacklist_characters=_LINE_SEPARATORS,
)
"""Printable text characters safe to appear inside one joined input record."""

_RECORD = st.tuples(st.booleans(), st.text(_PRINTABLE, max_size=12)).map(
    lambda pair: f"ERROR {pair[1]}" if pair[0] else pair[1]
)
"""One generated record, forced to contain ERROR about half the time."""

_ERROR = re.compile(r"\bERROR\b")
"""The proposed predicate's Python model."""


def describe(outcome: model.ObservedOutcome) -> str:
    """Return a bounded description of a run, for an assertion message.

    Parameters
    ----------
    outcome : model.ObservedOutcome
        The run to describe.

    Returns
    -------
    str
        The timeout flag, or the status and captured bytes.
    """
    if outcome.timed_out:
        return "timed out"
    return (
        f"status {outcome.exit_status}, "
        f"stdout {outcome.stdout!r}, stderr {outcome.stderr!r}"
    )


def agreement_failure(
    job: model.CorpusJob,
    case: model.JobCase,
    implementation: model.ScriptImplementation,
    outcome: model.ObservedOutcome,
) -> str | None:
    """Return why an outcome may not pass, or ``None`` when it may.

    For example, a declared divergence whose run now agrees returns a
    diagnostic, so a stale declaration cannot hide a mistaken expectation, and
    a timed-out run is classified as an unexpected difference rather than
    accepted by virtue of the empty output a timeout leaves behind.

    Returns
    -------
    str | None
        ``None`` when the run agreed or declared a genuine divergence;
        otherwise a diagnostic naming the pair and what was observed.
    """
    agreement = comparison.evaluate_agreement(implementation, case, outcome)
    if agreement in {
        findings.Agreement.AGREED,
        findings.Agreement.DECLARED_DIVERGENCE,
    }:
        return None
    declaration = comparison.declared_divergence(implementation, case)
    if declaration is not None:
        expected = (
            f"declared {declaration.stdout!r} with status "
            f"{declaration.exit_status} on {case.case_id}"
        )
    else:
        expected = (
            f"expected {case.expected.stdout!r} with status {case.expected.exit_status}"
        )
    return (
        f"{job.job_id}/{case.case_id}: {implementation.path} is {agreement}, "
        f"{expected}; observed {describe(outcome)}"
    )


def test_corpus_is_non_vacuous() -> None:
    """The corpus must hold exactly the planned inventory.

    An equality, not a lower bound: a case added to ``job.toml`` without being
    accounted for here would otherwise pass unnoticed, and so would a case the
    loader silently dropped. Every other test in this module is parameterized
    over the corpus, so if the corpus empties, they all become passes rather
    than failures, and this test is what notices.
    """
    categories = {job.category for job in JOBS}
    counts = collections.Counter(job.category for job in JOBS)
    tags = {tag for _, case, _ in _SCRIPTS for tag in case.tags}
    why = (
        f"the corpus must hold {EXPECTED_JOB_COUNT} job(s) and "
        f"{EXPECTED_CASE_COUNT} case(s); found {len(JOBS)} job(s) and "
        f"{len(REFERENCE_RUNS)} case(s)"
    )
    assert len(JOBS) == EXPECTED_JOB_COUNT, why
    assert len(REFERENCE_RUNS) == EXPECTED_CASE_COUNT, why
    assert categories == EXPECTED_CATEGORIES, why
    assert dict(counts) == EXPECTED_CATEGORY_JOB_COUNTS, why
    why = f"every planned tag needs a case; missing {REQUIRED_TAGS - tags}"
    assert tags >= REQUIRED_TAGS, why
    divergences = {
        (job.job_id, case.case_id)
        for job, case, implementation in _SCRIPTS
        for divergence in implementation.divergences
        if divergence.case_id == case.case_id
    }
    why = f"declared divergences must match the plan; found {sorted(divergences)}"
    assert divergences == EXPECTED_DIVERGENCE_CASES, why


@pytest.mark.parametrize(("job", "case", "implementation"), REFERENCE_RUNS)
def test_reference_reproduces_expected(
    job: model.CorpusJob,
    case: model.JobCase,
    implementation: model.ScriptImplementation,
    process_runner_instance: process_runner.ProcessRunner,
) -> None:
    """The reference oracle must produce exactly the outcome the corpus specifies.

    The standard error is checked too, so the oracle cannot pass by crashing on
    a case that expects an ordinary result: an expected failure must announce
    itself with the failure category's prefix.

    The oracle runs with no awk available. It models proposed pokie semantics
    in pure Python, so a run that needed awk would be a defect in the corpus
    rather than a missing dependency, and this makes that defect an
    ``EvidenceFormatError`` instead of a silently different result.
    """
    runner = dataclasses.replace(process_runner_instance, awk_executable=None)
    outcome = runner.run(implementation, case)
    why = (
        f"{job.job_id}/{case.case_id}: expected {case.expected.stdout!r} and "
        f"status {case.expected.exit_status}; observed {describe(outcome)}"
    )
    assert outcome.stdout == case.expected.stdout, why
    assert outcome.exit_status == case.expected.exit_status, why
    if case.expected.failure is model.Failure.NONE:
        assert outcome.stderr == b"", why
    else:
        assert outcome.stderr.startswith(f"{case.expected.failure} error:".encode()), (
            why
        )


@pytest.mark.parametrize(("job", "case", "implementation"), ALTERNATIVE_RUNS)
def test_alternative_agrees_or_declares_divergence(
    job: model.CorpusJob,
    case: model.JobCase,
    implementation: model.ScriptImplementation,
    process_runner_instance: process_runner.ProcessRunner,
) -> None:
    """An alternative must agree unless it declares a divergence on that case.

    The second half matters as much as the first: a declaration whose case now
    agrees is stale, and a stale declaration would otherwise hide a mistaken
    expectation. A declared divergence must also match its declared alternative
    outcome, so a timeout or crash with unrelated output is rejected.

    The awk this skip reasons about is read off the runner that would start
    it, so a missing interpreter is a skip here rather than a silent pass.
    """
    skip_without_awk(job, implementation, process_runner_instance)
    outcome = process_runner_instance.run(implementation, case)
    failure = agreement_failure(job, case, implementation, outcome)
    assert failure is None, failure
    declaration = comparison.declared_divergence(implementation, case)
    if declaration is None:
        return
    rejected = (
        ("timeout", dataclasses.replace(outcome, timed_out=True)),
        (
            "crash",
            model.ObservedOutcome(b"", b"awk: crash\n", 2),
        ),
    )
    for label, relabelled in rejected:
        rejection = agreement_failure(job, case, implementation, relabelled)
        assert rejection is not None, (
            f"{job.job_id}/{case.case_id}: {implementation.path} accepted a {label}"
        )


def _model_output(records: list[str]) -> bytes:
    """Return the exact bytes the proposed program must print for ``records``.

    Returns
    -------
    bytes
        Every matching record in input order, each newline-terminated.
    """
    matching = (record for record in records if _ERROR.search(record) is not None)
    return "".join(f"{record}\n" for record in matching).encode("utf-8")


def filter_input(records: list[str]) -> bytes:
    """Join generated records into a standard-input byte stream.

    Returns
    -------
    bytes
        The records separated and terminated by newlines.
    """
    return "".join(f"{record}\n" for record in records).encode("utf-8")


def test_filter_model_rejects_a_sorted_output() -> None:
    """A sorted output must fail the model for a pinned out-of-order input.

    The negative control proves the model is not vacuous: an implementation
    that sorts records would satisfy order-insensitive checks but fails this
    one.
    """
    pinned = ["ERROR two", "ERROR one"]
    sorted_output = b"ERROR one\nERROR two\n"
    assert _model_output(pinned) == b"ERROR two\nERROR one\n", "order must matter"
    assert _model_output(pinned) != sorted_output, "sorted output must be rejected"


@hyp.given(records=st.lists(_RECORD, max_size=20))
@hyp.settings(max_examples=25, deadline=None)
def test_filter_reference_matches_ordered_model(
    records: list[str],
    repository_jobs: tuple[model.CorpusJob, ...],
    process_runner_instance: process_runner.ProcessRunner,
) -> None:
    """The filter-error-lines oracle matches an independent ordered model.

    The property runs the real subprocess through standard input, so it covers
    both order and completeness; an implementation that printed nothing would
    fail any generated input containing ERROR.
    """
    job = next(job for job in repository_jobs if job.job_id == "filter-error-lines")
    reference = implementation_of(job, model.ScriptKind.REFERENCE)
    case = model.JobCase(
        case_id="generated",
        tags=(),
        operands=("-",),
        inputs=(model.InputFile("generated.log", filter_input(records)),),
        expected=model.ExpectedOutcome(b"", 0, model.Failure.NONE),
        earliest_task="2.1.3",
    )
    outcome = process_runner_instance.run(reference, case)
    why = f"input {records!r} must produce the ordered model output"
    assert outcome.stdout == _model_output(records), why
    assert outcome.exit_status == 0, why
