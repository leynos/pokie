#!/usr/bin/env python3
"""Reference oracle for the filter-server-errors job.

It models default whitespace field splitting, the explicit ASCII digit guard,
and the Common Log Format positions named by the proposed program.

Usage: ``reference.py [FILE ...]``; no operands reads standard input.
"""

import pathlib
import sys
import typing as typ

if typ.TYPE_CHECKING:
    import collections.abc as cabc

_SERVER_ERROR = 500
_MIN_FIELDS = 9
_PATH_INDEX = 6
_STATUS_INDEX = 8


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
    """Print the path field of every record with a numeric 5xx status.

    Parameters
    ----------
    records : collections.abc.Iterable[str]
        Decoded records in input order.
    """
    for record in records:
        fields = record.split()
        if len(fields) < _MIN_FIELDS:
            continue
        status = fields[_STATUS_INDEX]
        if not (status.isascii() and status.isdigit()):
            continue
        if int(status) >= _SERVER_ERROR:
            print(fields[_PATH_INDEX])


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
    raise SystemExit(run_operands(sys.argv[1:]))
