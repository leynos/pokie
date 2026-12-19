#!/usr/bin/env python3
"""Reference oracle for the validate-request-ids job.

The preserving hexstr and digits adapters keep the original text on success,
including leading zeros, and reject without consuming the record.

Usage: ``reference.py [FILE ...]``; no operands reads standard input.
"""

import pathlib
import re
import string
import sys
import typing as typ

if typ.TYPE_CHECKING:
    import collections.abc as cabc

_REQUEST = re.compile(r"req=(\S+) ms=(\S+)")
_HEX = frozenset(string.hexdigits)
_DIGITS = frozenset(string.digits)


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


def matching_records(operands: cabc.Sequence[str]) -> cabc.Iterator[str]:
    """Yield decoded records from the operands or standard input.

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


def apply_program(records: cabc.Iterable[str]) -> None:
    """Apply the request rule and print the malformed total.

    Parameters
    ----------
    records : collections.abc.Iterable[str]
        Decoded records in input order.
    """
    malformed = 0
    for record in records:
        match = _REQUEST.search(record)
        if match is None:
            continue
        rid, ms = match.groups()
        is_valid = all(char in _HEX for char in rid) and all(
            char in _DIGITS for char in ms
        )
        if is_valid:
            print(rid, ms)
        else:
            malformed += 1
    print(f"malformed {malformed}")


def main(operands: list[str]) -> int:
    """Run the program and return its exit status.

    Parameters
    ----------
    operands : list[str]
        File names to read; empty, or ``["-"]``, means standard input.

    Returns
    -------
    int
        The process exit status.
    """
    try:
        apply_program(matching_records(operands))
    except OSError as error:
        print(f"input error: {error}", file=sys.stderr)
        return 1
    except UnicodeDecodeError:
        print("input error: invalid UTF-8", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
