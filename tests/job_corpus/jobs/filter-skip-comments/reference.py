#!/usr/bin/env python3
"""Reference oracle for the filter-skip-comments job.

The program has three ordered rules: a comment rule that skips the remaining
rules with ``next``, an error rule, and a long-record rule.

Usage: ``reference.py [FILE ...]``; no operands reads standard input.
"""

import pathlib
import re
import sys
import typing as typ

if typ.TYPE_CHECKING:
    import collections.abc as cabc

_COMMENT = re.compile(r"^#")
_ERROR = re.compile(r"ERROR")
_LONG_RECORD_FIELDS = 2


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
        yield raw.decode("utf-8").rstrip("\r\n")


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


def apply_rules(records: cabc.Iterable[str]) -> None:
    """Apply the three ordered rules to every record.

    Parameters
    ----------
    records : collections.abc.Iterable[str]
        Decoded records from every input, in delivery order.
    """
    count = 0
    for record in records:
        count += 1
        if _COMMENT.search(record) is not None:
            continue
        if _ERROR.search(record) is not None:
            print("error:", record)
        if len(record.split()) > _LONG_RECORD_FIELDS:
            print("long:", count)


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
