#!/usr/bin/env python3
"""Reference oracle for the aggregate-status-counts job.

An input failure stops before ``end:`` runs, so no partial aggregate is
printed. On normal completion, statuses print in sorted order.

Usage: ``reference.py [FILE ...]``; no operands reads standard input.
"""

import collections
import collections.abc as cabc
import pathlib
import sys

_MIN_FIELDS = 9
_STATUS_FIELD = 8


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


def collect(records: cabc.Iterable[str]) -> collections.Counter[str]:
    """Count every status field from records with at least nine fields.

    Parameters
    ----------
    records : collections.abc.Iterable[str]
        Decoded records in input order.

    Returns
    -------
    collections.Counter[str]
        Status counts keyed by status text.
    """
    counts: collections.Counter[str] = collections.Counter()
    for record in records:
        fields = record.split()
        if len(fields) >= _MIN_FIELDS:
            counts[fields[_STATUS_FIELD]] += 1
    return counts


def run_operands(operands: cabc.Sequence[str]) -> int:
    """Process the named files or standard input and return the exit status.

    Parameters
    ----------
    operands : collections.abc.Sequence[str]
        File names to read; empty, or ``["-"]``, means standard input.

    Returns
    -------
    int
        The process exit status.
    """
    counts: collections.Counter[str] = collections.Counter()
    try:
        if not operands or list(operands) == ["-"]:
            counts.update(collect(iterate_records(sys.stdin.buffer)))
        else:
            for operand in operands:
                with pathlib.Path(operand).open("rb") as handle:
                    counts.update(collect(iterate_records(handle)))
    except OSError as error:
        print(f"input error: {error}", file=sys.stderr)
        return 1
    except UnicodeDecodeError:
        print("input error: invalid UTF-8", file=sys.stderr)
        return 1
    for status, total in sorted(counts.items()):
        print(status, total)
    return 0


if __name__ == "__main__":
    raise SystemExit(run_operands(sys.argv[1:]))
