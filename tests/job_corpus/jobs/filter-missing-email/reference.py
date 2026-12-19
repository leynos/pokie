#!/usr/bin/env python3
"""Reference oracle for the filter-missing-email job.

The program configures a literal comma separator; fields split on that literal
separator and an out-of-range field reads as an empty string.

Usage: ``reference.py [FILE ...]``; no operands reads standard input.
"""

import pathlib
import sys
import typing as typ

if typ.TYPE_CHECKING:
    import collections.abc as cabc

_SEPARATOR = ","
_EMAIL_FIELD_INDEX = 2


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


def apply_rule(records: cabc.Iterable[str]) -> None:
    """Print the first field when the third field is empty or absent.

    Parameters
    ----------
    records : collections.abc.Iterable[str]
        Decoded records in input order.
    """
    for record in records:
        fields = record.split(_SEPARATOR)
        third = fields[_EMAIL_FIELD_INDEX] if len(fields) > _EMAIL_FIELD_INDEX else ""
        if not third:
            print(fields[0])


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
        if not operands or list(operands) == ["-"]:
            apply_rule(iterate_records(sys.stdin.buffer))
        else:
            for operand in operands:
                with pathlib.Path(operand).open("rb") as handle:
                    apply_rule(iterate_records(handle))
    except OSError as error:
        print(f"input error: {error}", file=sys.stderr)
        return 1
    except UnicodeDecodeError:
        print("input error: invalid UTF-8", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(process(sys.argv[1:]))
