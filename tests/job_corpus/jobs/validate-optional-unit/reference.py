#!/usr/bin/env python3
"""Reference oracle for the validate-optional-unit job.

Named captures form the mapping view a case matches. An unmatched optional
capture is ``None``; the case guard and mapping patterns select the output.

Usage: ``reference.py [FILE ...]``; no operands reads standard input.
"""

import pathlib
import re
import sys
import typing as typ

if typ.TYPE_CHECKING:
    import collections.abc as cabc

_SIZE = re.compile(r"size=(?P<n>\d+)(?: unit=(?P<unit>\w+))?")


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


def apply_program(records: cabc.Iterable[str]) -> None:
    """Apply the named-capture cases to every matching record.

    Parameters
    ----------
    records : collections.abc.Iterable[str]
        Decoded records in input order.
    """
    for record in records:
        match = _SIZE.search(record)
        if match is None:
            continue
        captures = match.groupdict()
        if captures["unit"] is None:
            print(int(captures["n"]), "bytes")
        elif captures["unit"] == "KiB":
            print(int(captures["n"]) * 1024, "bytes")
        else:
            print("unknown unit", captures["unit"])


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
    except OSError as error:
        print(f"input error: {error}", file=sys.stderr)
        return 1
    except UnicodeDecodeError:
        print("input error: invalid UTF-8", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(process(sys.argv[1:]))
