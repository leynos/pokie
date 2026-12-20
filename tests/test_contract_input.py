"""Host evidence for input ownership (LEM-IN-2, INV-IN-1, and INPUT-6/7/10).

Exercises the pure input, field and text record models in
`contract_ratification.records_model` and the byte decoding strategies in
`contract_ratification.adapters.host_reader`. Generated and explicit cases
cover record splitting, incremental decoding, rejected readers, UTF-16 BOMs,
decode failures, the input guard, and field-splitting edges.
"""

import typing as typ

import hypothesis as hyp
import pytest
from contract_ratification import ports, records_model
from contract_ratification.adapters import host_reader
from hypothesis import strategies as st

ALPHABET = (
    "a",
    "é",
    "\n",
    "\r",
    "\u2028",
    "\u2029",
    "\x1e",
    "\x1d",
    "\x1c",
    "\v",
    "\f",
    "\u0085",
)
"""Characters in the splitting property; U+2028 precedes other extra splits."""
TEXTS = st.lists(st.sampled_from(ALPHABET), max_size=24).map("".join)


def _expected(text: str) -> ports.Records:
    """Return the reference model's record outcome for valid UTF-8 text.

    Returns
    -------
    ports.Records
    """
    return ports.Records(records=records_model.RecordModel.records(text))


@hyp.given(text=TEXTS)
@hyp.example(text="")
@hyp.example(text="\n")
@hyp.example(text="\r")
@hyp.example(text="\r\n")
@hyp.example(text="a\rb\n")
@hyp.example(text="a\r")
@hyp.example(text="a\vb\fc\x1cd\x1de\x1ef\u0085g\u2028h\u2029i")
@hyp.example(text="\v")
@hyp.example(text="\f")
@hyp.example(text="\x1c")
@hyp.example(text="\x1d")
@hyp.example(text="\x1e")
@hyp.example(text="\u0085")
@hyp.example(text="\u2028")
@hyp.example(text="\u2029")
def test_record_splitting_matches_model(text: str) -> None:
    """The chosen reader splits records exactly as the reference model does."""
    actual = host_reader.IncrementalReader().records(text.encode(), "utf-8")
    expected = _expected(text)
    why = f"text={text!r} expected={expected!r} actual={actual!r}"
    assert actual == expected, why


def _failing_text(adapter: ports.RecordSource) -> str:
    """Run the splitting property against an adapter and return the shrunk text.

    Returns
    -------
    str
        The shrunk falsifying text.
    """
    seen: list[str] = []

    @hyp.settings(database=None, report_multiple_bugs=False, derandomize=True)
    @hyp.given(text=TEXTS)
    def property_(text: str) -> None:
        """Check one adapter against the record model."""
        seen.append(text)
        actual = adapter.records(text.encode(), "utf-8")
        expected = _expected(text)
        why = f"text={text!r} expected={expected!r} actual={actual!r}"
        assert actual == expected, why

    with pytest.raises(AssertionError):
        property_()
    return seen[-1]


def test_universal_newlines_fails_on_carriage_return() -> None:
    """Universal newlines split on a lone CR, where the rule keeps it."""
    shrunk = _failing_text(host_reader.UniversalNewlines())
    why = f"the shrunk text must contain a carriage return: {shrunk!r}"
    assert "\r" in shrunk, why


def test_split_lines_fails_on_unicode_separator() -> None:
    """`str.splitlines` splits on U+2028, where the rule keeps it as content."""
    shrunk = _failing_text(host_reader.SplitLines())
    why = f"the shrunk text must contain U+2028: {shrunk!r}"
    assert "\u2028" in shrunk, why


def _assert_decode_failure(
    outcome: ports.Records, operand: str, line: int, nr: int
) -> ports.RecordFailure:
    """Assert that a reader reported a decode failure at a location.

    Returns
    -------
    ports.RecordFailure
    """
    why = f"decode failure expected: {outcome!r}"
    failure = outcome.failure
    assert failure is not None, why
    assert failure.operand == operand, why
    assert failure.line == line, why
    assert failure.nr == nr, why
    return failure


def _assert_incremental_records(
    data: bytes, encoding: str, operand: str, expected: tuple[str, ...]
) -> None:
    """Assert incremental decoding yields records then fails at line two."""
    outcome = host_reader.IncrementalReader(operand=operand).records(data, encoding)
    why = f"incremental decoding must yield {expected!r} then fail: {outcome!r}"
    assert outcome.records == expected, why
    _assert_decode_failure(outcome, operand, 2, 2)


def test_incremental_decode_stops_before_invalid_byte() -> None:
    """Complete records before an invalid byte are delivered, with its location."""
    data = b"ok\n\xff\nlater\n"
    outcome = host_reader.IncrementalReader(operand="bad.txt").records(data, "utf-8")
    why = f"records before the decode error must survive, got {outcome!r}"
    assert outcome.records == ("ok",), why
    failure = _assert_decode_failure(outcome, "bad.txt", 2, 2)
    assert "--encoding" in failure.message, failure.message
    earlier = host_reader.IncrementalReader(operand="bad.txt", prior_nr=4)
    later = earlier.records(data, "utf-8")
    number = _assert_decode_failure(later, "bad.txt", 2, 6)
    assert number.nr == 6, f"NR plus one must be global: {number!r}"
    control = host_reader.UniversalNewlines().records(data, "utf-8")
    assert not control.records, f"text mode delivers no complete record: {control!r}"
    assert control.failure is not None, f"text mode must still fail: {control!r}"


def test_incremental_decode_retries_only_new_chunk_bytes() -> None:
    """A buffered leading byte is not counted twice when retrying an error."""
    data = b"a" * 8191 + b"\xc3\xa9\nok\n\xff"
    reader = host_reader.IncrementalReader(operand="split.txt")
    outcome = reader.records(data, "utf-8")
    expected = ("a" * 8191 + "é", "ok")
    why = f"the chunk-boundary prefix must decode before failing: {outcome!r}"
    assert outcome.records == expected, why
    _assert_decode_failure(outcome, "split.txt", 3, 3)


@pytest.mark.parametrize(
    ("data", "encoding", "operand", "expected"),
    [
        (b"\xef\xbb\xbfok\n\xff", "utf-8-sig", "bom.txt", ("ok",)),
        (b"ok\n\xe2\x82", "utf-8", "cut.txt", ("ok",)),
    ],
    ids=("stripped-bom", "truncated-eof"),
)
def test_incremental_decode_handles_boundaries_before_failure(
    data: bytes,
    encoding: str,
    operand: str,
    expected: tuple[str, ...],
) -> None:
    """BOM stripping and truncated EOF keep earlier records before failing."""
    _assert_incremental_records(data, encoding, operand, expected)


def test_incremental_decode_counts_decoded_lines_not_raw_lf_bytes() -> None:
    """A multibyte encoding's newline is counted after decoding, not as raw LF."""
    data = "\u010a\n".encode("utf-16-le") + b"\x00\xd8"
    _assert_incremental_records(data, "utf-16-le", "wide.txt", ("\u010a",))


def test_strict_decode_counts_decoded_lines() -> None:
    """Whole-operand decoding also counts decoded newlines for its failure line."""
    data = "\u010a\n".encode("utf-16-le") + b"\x00\xd8"
    reader = host_reader.StrictDecodeReference(operand="wide.txt")
    outcome = reader.records(data, "utf-16-le")
    _assert_decode_failure(outcome, "wide.txt", 2, 1)


def test_utf16_bom_decodes() -> None:
    """UTF-16 with a BOM decodes through one incremental decoder per operand."""
    data = "alpha\nbeta\n".encode("utf-16")
    expected = ports.Records(("alpha", "beta"))
    actual = host_reader.IncrementalReader().records(data, "utf-16")
    why = f"UTF-16 records must decode, expected {expected!r} got {actual!r}"
    assert actual == expected, why
    control = host_reader.PerRecordDecode().records(data, "utf-16")
    assert control != expected, f"per-record decoding must fail UTF-16: {control!r}"


def test_utf8_keeps_bom() -> None:
    """`utf-8` keeps the BOM, while `utf-8-sig` strips one per operand."""
    data = "﻿alpha\nbeta\n".encode()
    reader = host_reader.IncrementalReader()
    kept = reader.records(data, "utf-8")
    stripped = reader.records(data, "utf-8-sig")
    why = "the BOM is content under utf-8 and stripped under utf-8-sig"
    assert kept.records == ("﻿alpha", "beta"), why
    assert stripped.records == ("alpha", "beta"), why
    control = host_reader.PerRecordDecode().records(data, "utf-8-sig")
    assert control.records == ("﻿alpha", "beta"), why


def test_inputless_program_reads_no_input() -> None:
    """A program with no rules and no end: reads none and rejects operands."""
    model = records_model.InputModel()
    plan = model.plan(has_rules=False, has_end=False, operands=())
    why = "an inputless program must not read input"
    assert plan.reads_input is False, why
    assert plan.status == 0, why
    rejected = model.plan(has_rules=False, has_end=False, operands=("a.txt",))
    assert rejected.reads_input is False, why
    assert rejected.status == 2, why
    assert "no input" in rejected.message, why
    end_only = model.plan(has_rules=False, has_end=True, operands=())
    assert end_only.reads_input is True, "an end: block still reads input"
    guard = host_reader.InputGuard(host_reader.IncrementalReader())
    empty = guard.read(plan, b"a\n", "utf-8")
    assert empty.records == (), why
    assert guard.reads == 0, f"the reader must stay untouched, calls={guard.reads}"


def test_field_split_edges() -> None:
    """Field splitting follows Python whitespace and literal-FS edge cases."""
    model = records_model.FieldModel()
    why = "default FS uses str.split() whitespace"
    assert model.fields("  a\tb  ", " ") == ("a", "b"), why
    assert model.fields("a\x1cb", " ") == ("a", "b"), why
    assert model.fields("a\xa0b", " ") == ("a", "b"), why
    assert not model.fields("", " "), why
    literal = "a literal separator leaves an empty record with NF 0"
    assert not model.fields("", ","), literal
    assert model.fields("a,b", ",") == ("a", "b"), literal
    assert model.fields("a\x1cb", ",") == ("a\x1cb",), literal
    assert model.fields("a\tb", "\t") == ("a", "b"), literal
    frozen = "start: overrides the preamble; otherwise the default holds"
    assert model.freeze(preamble_fs=",", start_fs="\t") == "\t", frozen
    assert model.freeze(preamble_fs=",", start_fs=None) == ",", frozen
    assert model.freeze(preamble_fs=None, start_fs=None) == " ", frozen
    invalid = "empty and regex-looking separators are rejected with a hint"
    assert model.validate_fs("") is not None, invalid
    assert model.validate_fs(".*") is not None, invalid
    assert "literal" in typ.cast("str", model.validate_fs(".*")), invalid
    assert model.validate_fs("::") is None, invalid


def test_strict_decode_reports_failure() -> None:
    """The adapter records an invalid byte's position and line."""
    outcome = host_reader.StrictDecodeReference().records(b"ok\n\xff\nlater\n", "utf-8")
    why = f"the adapter must report the decode failure: {outcome!r}"
    assert not outcome.records, why
    failure = outcome.failure
    assert failure is not None, why
    assert failure.line == 2, why
    assert failure.nr == 1, why
    assert "invalid utf-8 byte at offset 3" in failure.message, why


def test_rejected_readers_cover_decode_errors_and_edges() -> None:
    """SplitLines fails on invalid UTF-8; PerRecordDecode handles empty and CR."""
    split = host_reader.SplitLines(operand="bad.bin").records(b"\xff", "utf-8")
    why = f"SplitLines must fail invalid UTF-8: {split!r}"
    assert not split.records, why
    _assert_decode_failure(split, "bad.bin", 1, 1)
    per_record = host_reader.PerRecordDecode()
    empty = per_record.records(b"", "utf-8")
    assert not empty.records, f"empty input has no records: {empty!r}"
    assert empty.failure is None, f"empty input does not fail: {empty!r}"
    stripped = per_record.records(b"a\r\nb\r", "utf-8")
    assert stripped.records == ("a", "b"), f"CR is stripped: {stripped!r}"


def test_input_guard_reads_when_the_plan_consumes_input() -> None:
    """A plan that reads input forwards the read and counts it."""
    model = records_model.InputModel()
    plan = model.plan(has_rules=True, has_end=False, operands=())
    guard = host_reader.InputGuard(host_reader.IncrementalReader())
    outcome = guard.read(plan, b"a\nb\n", "utf-8")
    why = f"reading plans must reach the reader: {outcome!r}"
    assert outcome.records == ("a", "b"), why
    assert guard.reads == 1, f"one read must be counted, got {guard.reads}"
