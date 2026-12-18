"""Host sketches for input ownership (LEM-IN-2, INV-IN-1, and INPUT-6/7/10).

A host sketch is a reader strategy over raw operand bytes that models how the
host decodes and splits records. This module supplies the adapter reference
decoder `StrictDecodeReference`, the chosen `IncrementalReader`, the rejected
`UniversalNewlines`, `SplitLines` and `PerRecordDecode` strategies, and
`InputGuard`, all consumed by `tests/test_contract_input.py`. Each reader
exposes the `ports.RecordSource` method; decoding failures are built here so
`contract_ratification.records_model` remains a pure text model.
"""

import codecs
import dataclasses
import io

from contract_ratification import ports, records_model

_CHUNK = 8192


@dataclasses.dataclass(frozen=True, slots=True)
class StrictDecodeReference:
    """Reference adapter: strict whole-operand decode, then domain splitting."""

    operand: str = ""

    def records(self, data: bytes, encoding: str = "utf-8") -> ports.Records:
        """Decode one operand strictly and split its text through the domain.

        Returns
        -------
        ports.Records
        """
        try:
            text = data.decode(encoding, errors="strict")
        except UnicodeDecodeError as error:
            line = data.count(b"\n", 0, error.start) + 1
            return ports.Records(
                records=(),
                failure=ports.RecordFailure(
                    operand=self.operand,
                    line=line,
                    nr=1,
                    message=f"invalid {encoding} byte at offset {error.start}",
                ),
            )
        return ports.Records(records=records_model.RecordModel.records(text))


def _decode_error(
    operand: str, data: bytes, position: int, nr: int
) -> ports.RecordFailure:
    """Build the failure for a strict decode error at a byte offset.

    Returns
    -------
    ports.RecordFailure
    """
    line = data.count(b"\n", 0, position) + 1
    message = f"{operand}: line {line}, NR {nr}: invalid input; pass --encoding"
    return ports.RecordFailure(operand=operand, line=line, nr=nr, message=message)


def _emit(text: str, pending: str, records: list[str]) -> str:
    """Append text and drain every newline-terminated record.

    Returns
    -------
    str
        The unterminated remainder.
    """
    pending += text
    while "\n" in pending:
        segment, pending = pending.split("\n", 1)
        records.append(segment.removesuffix("\r"))
    return pending


def _finish(pending: str, records: list[str]) -> tuple[str, ...]:
    """Append the final unterminated record, removing a trailing CR.

    Returns
    -------
    tuple[str, ...]
    """
    if pending:
        records.append(pending.removesuffix("\r"))
    return tuple(records)


class _Adapter:
    """Shared record source parameterized by a decoding strategy."""

    def __init__(self, *, operand: str = "<input>", prior_nr: int = 0) -> None:
        """Store the operand name and records delivered before it.

        Parameters
        ----------
        operand : str
            The operand name reported in failures.
        prior_nr : int
            Records delivered before this operand.
        """
        self.operand = operand
        self.prior_nr = prior_nr


class IncrementalReader(_Adapter):
    """Chosen strategy: one stateful incremental decoder per operand."""

    def records(self, data: bytes, encoding: str = "utf-8") -> ports.Records:
        """Decode incrementally and deliver complete records before an error.

        Returns
        -------
        ports.Records
        """
        decoder = codecs.getincrementaldecoder(encoding)(errors="strict")
        records: list[str] = []
        pending = ""
        offset = 0
        while offset < len(data):
            chunk = data[offset : offset + _CHUNK]
            state = decoder.getstate()
            try:
                text = decoder.decode(chunk, final=False)
            except UnicodeDecodeError as error:
                decoder.setstate(state)
                prefix = decoder.decode(chunk[: error.start], final=False)
                _emit(prefix, pending, records)
                failure = _decode_error(
                    self.operand,
                    data,
                    offset + error.start,
                    self.prior_nr + len(records) + 1,
                )
                return ports.Records(records=tuple(records), failure=failure)
            pending = _emit(text, pending, records)
            offset += len(chunk)
        try:
            tail = decoder.decode(b"", final=True)
        except UnicodeDecodeError:
            failure = _decode_error(
                self.operand,
                data,
                len(data),
                self.prior_nr + len(records) + 1,
            )
            return ports.Records(records=tuple(records), failure=failure)
        pending = _emit(tail, pending, records)
        return ports.Records(records=_finish(pending, records))


class UniversalNewlines(_Adapter):
    """Rejected strategy: text-mode iteration with universal newlines."""

    def records(self, data: bytes, encoding: str = "utf-8") -> ports.Records:
        """Read lines through a text stream, buffering before decoding errors.

        Returns
        -------
        ports.Records
        """
        stream = io.TextIOWrapper(io.BytesIO(data), encoding=encoding, newline=None)
        records: list[str] = []
        try:
            records.extend(line.removesuffix("\n") for line in stream)
        except UnicodeDecodeError as error:
            failure = _decode_error(
                self.operand,
                data,
                max(error.start, 0),
                self.prior_nr + len(records) + 1,
            )
            return ports.Records(records=tuple(records), failure=failure)
        return ports.Records(records=tuple(records))


class SplitLines(_Adapter):
    """Rejected strategy: `str.splitlines` splits on Unicode line boundaries."""

    def records(self, data: bytes, encoding: str = "utf-8") -> ports.Records:
        """Decode the operand, then split on every Unicode line boundary.

        Returns
        -------
        ports.Records
        """
        decoder = codecs.getincrementaldecoder(encoding)(errors="strict")
        try:
            text = decoder.decode(data, final=True)
        except UnicodeDecodeError as error:
            return ports.Records(
                records=(),
                failure=_decode_error(
                    self.operand,
                    data,
                    max(error.start, 0),
                    self.prior_nr + 1,
                ),
            )
        return ports.Records(records=tuple(text.splitlines()))


class PerRecordDecode(_Adapter):
    """Rejected strategy: split raw bytes on LF and decode each record alone."""

    def records(self, data: bytes, encoding: str = "utf-8") -> ports.Records:
        """Decode each raw record independently, without stream state.

        Returns
        -------
        ports.Records
        """
        if data == b"":
            return ports.Records(records=())
        codec = "utf-8" if encoding.startswith("utf-8") else encoding
        pieces = data.split(b"\n")
        if pieces[-1] == b"":
            pieces.pop()
        records: list[str] = []
        for index, raw in enumerate(pieces):
            if raw.endswith(b"\r"):
                raw = raw[:-1]
            try:
                records.append(raw.decode(codec, errors="strict"))
            except UnicodeDecodeError as error:
                position = data.find(b"\n", index) + error.start
                return ports.Records(
                    records=tuple(records),
                    failure=_decode_error(
                        self.operand,
                        data,
                        max(position, 0),
                        self.prior_nr + len(records) + 1,
                    ),
                )
        return ports.Records(records=tuple(records))


class InputGuard:
    """Reference guard for INPUT-6: reads nothing when input is not consumed."""

    def __init__(self, reader: ports.RecordSource) -> None:
        """Wrap one reader and count calls made to it.

        Parameters
        ----------
        reader : ports.RecordSource
            The underlying reader.
        """
        self._reader = reader
        self.reads = 0

    def read(
        self, plan: records_model.InputPlan, data: bytes, encoding: str = "utf-8"
    ) -> ports.Records:
        """Read only when the plan consumes input.

        Returns
        -------
        ports.Records
        """
        if not plan.reads_input:
            return ports.Records(records=())
        self.reads += 1
        return self._reader.records(data, encoding)
