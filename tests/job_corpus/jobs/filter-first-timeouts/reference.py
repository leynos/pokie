#!/usr/bin/env python3
"""Reference oracle for the filter-first-timeouts job.

The program exits after printing the second matching record. Under the
proposed lifecycle, pokie ``exit`` still runs ``end:``, and ``NR`` counts only
records already delivered.

Usage: ``reference.py [FILE ...]``; no operands reads standard input.
"""

import pathlib
import re
import sys
import typing as typ

if typ.TYPE_CHECKING:
    import collections.abc as cabc

_TIMEOUT = re.compile(r"timeout")
_SHOWN_LIMIT = 2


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


def apply_program(records: cabc.Iterable[str]) -> int:
    """Apply the rule, printing the final count after normal exit.

    Parameters
    ----------
    records : collections.abc.Iterable[str]
        Decoded records in input order.

    Returns
    -------
    int
        The number of records delivered when the program ended.
    """
    shown = 0
    count = 0
    for record in records:
        count += 1
        if _TIMEOUT.search(record) is not None:
            print(record)
            shown += 1
            if shown == _SHOWN_LIMIT:
                break
    print(f"read {count}")
    return count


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
            apply_program(iterate_records(sys.stdin.buffer))
        else:
            for operand in operands:
                with pathlib.Path(operand).open("rb") as handle:
                    apply_program(iterate_records(handle))
    except UnicodeDecodeError:
        print("input error: invalid UTF-8", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(process(sys.argv[1:]))
