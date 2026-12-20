#!/usr/bin/env python3
"""Reference oracle for the validate-last-good-uid job.

This is the binding-transaction witness: a case whose guard rejects must not
publish its candidate binding, so the previously committed ``uid`` survives.
Native Python ``match`` would leave ``uid`` at ``-1``; the proposed semantics
do not, so the oracle models the transaction explicitly.

Usage: ``reference.py [FILE ...]``; no operands reads standard input.
"""

import pathlib
import re
import sys
import typing as typ

if typ.TYPE_CHECKING:
    import collections.abc as cabc

_UID = re.compile(r"uid=(\S+)")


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


def apply_program(records: cabc.Iterable[str]) -> None:
    """Apply the guarded case and print the surviving binding and count once.

    Parameters
    ----------
    records : collections.abc.Iterable[str]
        Decoded records from every input, in delivery order.
    """
    uid = None
    accepted = 0
    for record in records:
        match = _UID.search(record)
        if match is None:
            continue
        try:
            candidate = int(match.group(1), 10)
        except (ValueError, TypeError):  # fmt: skip
            continue
        # The guard `uid >= 0` sees the candidate binding, but the binding is
        # committed only if the case accepts; otherwise `uid` is untouched.
        if candidate >= 0:
            uid = candidate
            accepted += 1
    print(uid, accepted)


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
        apply_program(iterate_operands(operands))
    except OSError as error:
        print(f"input error: {error}", file=sys.stderr)
        return 1
    except UnicodeDecodeError:
        print("input error: invalid UTF-8", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(process(sys.argv[1:]))
