#!/usr/bin/env python3
"""Reference oracle for the filter-complete-rows job.

Each record after the first has three fields converted to floats. The first
conversion failure raises a control signal that runs the enclosing ``finally``
and leaves only the current record, so the row is not printed while later rows
continue. ``seen`` counts every attempted field, including the one whose
conversion failed, and ``skipped`` counts the failed rows.

Usage: ``reference.py [FILE ...]``; no operands reads standard input.
"""

import pathlib
import sys
import typing as typ

if typ.TYPE_CHECKING:
    import collections.abc as cabc

_FIRST_DATA_RECORD = 1
_NUMERIC_FIELDS = 3


def iterate_records(stream: cabc.Iterable[bytes]) -> cabc.Iterator[str]:
    """Yield decoded records from a binary stream, one record at a time.

    Parameters
    ----------
    stream : collections.abc.Iterable[bytes]
        A binary, line-buffered stream.

    Yields
    ------
    str
        One record with its line terminator removed.
    """
    for raw in stream:
        text = raw.decode("utf-8").removesuffix("\n")
        yield text.removesuffix("\r")


def iterate_operands(operands: cabc.Sequence[str]) -> cabc.Iterator[str]:
    """Yield records from each named file in order, or standard input.

    Parameters
    ----------
    operands : collections.abc.Sequence[str]
        File names to read; empty, or ``["-"]``, means standard input.

    Yields
    ------
    str
        One record with its line terminator removed.
    """
    if not operands or list(operands) == ["-"]:
        yield from iterate_records(sys.stdin.buffer)
        return
    for operand in operands:
        with pathlib.Path(operand).open("rb") as handle:
            yield from iterate_records(handle)


def convert_fields(fields: cabc.Sequence[str]) -> tuple[list[float], int, bool]:
    """Convert the row's three numeric fields, modelling ``next`` unwinding.

    Missing fields read as empty strings, so a short row fails its first
    out-of-range conversion rather than silently shrinking the field list.

    Parameters
    ----------
    fields : collections.abc.Sequence[str]
        Fields of one comma-split record, starting with the row name.

    Returns
    -------
    tuple[list[float], int, bool]
        Converted values, attempted field count, and whether ``next`` fired.
    """
    values: list[float] = []
    attempted = 0
    for index in range(1, _NUMERIC_FIELDS + 1):
        text = fields[index] if index < len(fields) else ""
        aborted = False
        try:
            values.append(float(text))
        except ValueError:
            aborted = True
        finally:
            attempted += 1
        if aborted:
            return values, attempted, True
    return values, attempted, False


def apply_rules(records: cabc.Iterable[str]) -> None:
    """Print complete rows and the seen and skipped counts.

    Parameters
    ----------
    records : collections.abc.Iterable[str]
        Decoded records in input order.
    """
    seen = 0
    skipped = 0
    for number, record in enumerate(records, start=1):
        if number <= _FIRST_DATA_RECORD:
            continue
        fields = record.split(",")
        values, attempted, aborted = convert_fields(fields)
        seen += attempted
        if aborted:
            skipped += 1
            continue
        print(fields[0], sum(values))
    print(seen, skipped)


def process(operands: cabc.Sequence[str]) -> int:
    """Read the operands or standard input and return the exit status.

    Parameters
    ----------
    operands : collections.abc.Sequence[str]
        File names to read; empty, or ``["-"]``, means standard input.

    Returns
    -------
    int
        The process exit status.
    """
    try:
        apply_rules(iterate_operands(operands))
    except OSError as error:
        print(f"input error: {error}", file=sys.stderr)
        return 1
    except UnicodeDecodeError:
        print("input error: invalid UTF-8", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(process(sys.argv[1:]))
