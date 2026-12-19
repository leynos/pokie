#!/usr/bin/env python3
"""Reference oracle for the filter-error-lines job.

This script models proposed pokie semantics directly: records are decoded one
at a time, and the regex predicate is searched against the record text.

Usage: ``reference.py [FILE ...]``; no operands reads standard input.
"""

import pathlib
import re
import sys
import typing as typ

if typ.TYPE_CHECKING:
    import collections.abc as cabc

_ERROR_WORD = re.compile(r"\bERROR\b")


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
    """Print every record matching the ERROR predicate.

    Parameters
    ----------
    records : collections.abc.Iterable[str]
        Decoded records in input order.
    """
    for record in records:
        if _ERROR_WORD.search(record) is not None:
            print(record)


def read_operands(operands: cabc.Sequence[str]) -> int:
    """Process the operands, defaulting to standard input.

    Parameters
    ----------
    operands : collections.abc.Sequence[str]
        File names to read; empty, or ``["-"]``, means standard input.

    Returns
    -------
    int
        The process exit status: 0 on success, 1 on an input failure.
    """
    try:
        if not operands or list(operands) == ["-"]:
            apply_rule(iterate_records(sys.stdin.buffer))
            return 0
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
    raise SystemExit(read_operands(sys.argv[1:]))
