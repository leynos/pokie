#!/usr/bin/env python3
"""Reference oracle for the aggregate-port-changes job.

A successful pattern and guard commit both bindings at once. The guard passes
the candidate port to ``changed``; that helper reads the committed port from
the program namespace, so it compares the candidate against the last accepted
port rather than against a tentative binding. A rejected guard or failed
adapter conversion leaves the committed port unchanged.

Usage: ``reference.py [FILE ...]``; no operands reads standard input.
"""

import pathlib
import re
import sys
import typing as typ

if typ.TYPE_CHECKING:
    import collections.abc as cabc

_LINE = re.compile(r"^svc=(\w+) port=(\S+)$")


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


def changed(candidate: int, committed: cabc.Mapping[str, int | None]) -> bool:
    """Compare a candidate port with the committed port.

    Parameters
    ----------
    candidate : int
        The guard's candidate binding.
    committed : collections.abc.Mapping[str, int | None]
        The program namespace visible to a helper.

    Returns
    -------
    bool
        Whether the candidate differs from the committed port.
    """
    return candidate != committed["port"]


def apply_rule(records: cabc.Iterable[str]) -> None:
    """Print changed ports, then the change and malformed counts.

    Parameters
    ----------
    records : collections.abc.Iterable[str]
        Decoded records in input order.
    """
    committed: dict[str, int | None] = {"port": None}
    changes = 0
    malformed = 0
    for record in records:
        match = _LINE.search(record)
        if match is None:
            continue
        name, text = match.groups()
        try:
            candidate = int(text)
        except ValueError:
            malformed += 1
            continue
        if changed(candidate, committed):
            committed["port"] = candidate
            changes += 1
            print(name, candidate)
    print(changes, malformed)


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
        apply_rule(iterate_operands(operands))
    except OSError as error:
        print(f"input error: {error}", file=sys.stderr)
        return 1
    except UnicodeDecodeError:
        print("input error: invalid UTF-8", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(process(sys.argv[1:]))
