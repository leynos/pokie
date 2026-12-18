"""Host evidence for input ownership (LEM-IN-2, INV-IN-1, and INPUT-6/7/10)."""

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
    return records_model.RecordModel().records(text.encode(), "utf-8")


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


def test_incremental_decode_stops_before_invalid_byte() -> None:
    """Complete records before an invalid byte are delivered, with its location."""
    data = b"ok\n\xff\nlater\n"
    outcome = host_reader.IncrementalReader(operand="bad.txt").records(data, "utf-8")
    why = f"records before the decode error must survive, got {outcome!r}"
    assert outcome.records == ("ok",), why
    failure = outcome.failure
    assert failure is not None, f"the invalid byte must fail: {outcome!r}"
    assert failure.operand == "bad.txt", why
    assert failure.line == 2, why
    assert failure.nr == 2, why
    assert "--encoding" in failure.message, failure.message
    earlier = host_reader.IncrementalReader(operand="bad.txt", prior_nr=4)
    later = earlier.records(data, "utf-8")
    number = later.failure
    assert number is not None, f"later operand must still fail: {later!r}"
    assert number.nr == 6, f"NR plus one must be global: {number!r}"
    control = host_reader.UniversalNewlines().records(data, "utf-8")
    assert not control.records, f"text mode delivers no complete record: {control!r}"
    assert control.failure is not None, f"text mode must still fail: {control!r}"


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
