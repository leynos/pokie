#!/usr/bin/env python3
"""Reference oracle for the aggregate-csv-by-header job.

The separator is a literal comma, and each operand has its own header: ``FNR``
resets at the start of every operand, so the first record of each file is
skipped. Records with at least two fields count their second field, and teams
print in sorted order after all input is read.

Usage: ``reference.py [FILE ...]``; no operands reads standard input.
"""

import collections
import pathlib
import sys
import typing as typ

if typ.TYPE_CHECKING:
    import collections.abc as cabc

_HEADER_RECORD = 1
_MIN_TEAM_FIELDS = 2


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


def split_fields(record: str) -> list[str]:
    """Split a record on the literal comma separator.

    Parameters
    ----------
    record : str
        One decoded record.

    Returns
    -------
    list[str]
        Its fields; an empty record has no fields, as with a literal ``FS``.
    """
    if not record:
        return []
    return record.split(",")


def collect_operand(
    records: cabc.Iterable[str],
    teams: collections.Counter[str],
) -> None:
    """Count teams from one operand, skipping its first record.

    Parameters
    ----------
    records : collections.abc.Iterable[str]
        Decoded records from one input operand.
    teams : collections.Counter[str]
        The mutable team counter shared across operands.
    """
    for number, record in enumerate(records, start=1):
        if number == _HEADER_RECORD:
            continue
        fields = split_fields(record)
        if len(fields) >= _MIN_TEAM_FIELDS:
            teams[fields[1]] += 1


def collect(
    operands: cabc.Sequence[str],
    teams: collections.Counter[str],
) -> None:
    """Read every operand in order, or standard input.

    Parameters
    ----------
    operands : collections.abc.Sequence[str]
        File names to read; empty, or ``["-"]``, means standard input.
    teams : collections.Counter[str]
        The mutable team counter shared across operands.
    """
    if not operands or list(operands) == ["-"]:
        collect_operand(iterate_records(sys.stdin.buffer), teams)
        return
    for operand in operands:
        with pathlib.Path(operand).open("rb") as handle:
            collect_operand(iterate_records(handle), teams)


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
    teams: collections.Counter[str] = collections.Counter()
    try:
        collect(operands, teams)
    except OSError as error:
        print(f"input error: {error}", file=sys.stderr)
        return 1
    except UnicodeDecodeError:
        print("input error: invalid UTF-8", file=sys.stderr)
        return 1
    for team, total in sorted(teams.items()):
        print(team, total)
    return 0


if __name__ == "__main__":
    raise SystemExit(process(sys.argv[1:]))
