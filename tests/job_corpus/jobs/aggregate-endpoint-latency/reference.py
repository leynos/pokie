#!/usr/bin/env python3
"""Reference oracle for the aggregate-endpoint-latency job.

Each operand is a separate input: records never merge across files. A matching
line whose latency is negative, non-finite, or unconvertible is counted as
rejected. Endpoints and the rejection summary print in deterministic order.

Usage: ``reference.py [FILE ...]``; no operands reads standard input.
"""

import collections
import collections.abc as cabc
import math
import pathlib
import re
import statistics
import sys

_LINE = re.compile(r"^(\S+) (\S+)$")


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


def parse_latency(text: str) -> float | None:
    """Convert a latency field with Python's float grammar and reject non-finite.

    Parameters
    ----------
    text : str
        The captured latency field.

    Returns
    -------
    float | None
        A finite non-negative latency, or ``None`` when the case rejects.
    """
    try:
        value = float(text)
    except (ValueError, TypeError):  # fmt: skip
        return None
    if value >= 0 and math.isfinite(value):
        return value
    return None


def collect(
    records: cabc.Iterable[str],
    samples: dict[str, list[float]],
) -> tuple[int, int]:
    """Accumulate accepted samples and return the rejected and total counts.

    Parameters
    ----------
    records : collections.abc.Iterable[str]
        Decoded records in input order.
    samples : dict[str, list[float]]
        The mutable endpoint-to-samples mapping.

    Returns
    -------
    tuple[int, int]
        The number of rejected records and the total number examined.
    """
    rejected = 0
    total = 0
    for record in records:
        total += 1
        match = _LINE.search(record)
        if match is None:
            continue
        endpoint, text = match.groups()
        latency = parse_latency(text)
        if latency is None:
            rejected += 1
        else:
            samples[endpoint].append(latency)
    return rejected, total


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
    samples: dict[str, list[float]] = collections.defaultdict(list)
    rejected = 0
    total = 0
    try:
        if not operands or list(operands) == ["-"]:
            rejected, total = collect(iterate_records(sys.stdin.buffer), samples)
        else:
            for operand in operands:
                with pathlib.Path(operand).open("rb") as handle:
                    part_rejected, part_total = collect(
                        iterate_records(handle), samples
                    )
                rejected += part_rejected
                total += part_total
    except OSError as error:
        print(f"input error: {error}", file=sys.stderr)
        return 1
    except UnicodeDecodeError:
        print("input error: invalid UTF-8", file=sys.stderr)
        return 1
    for endpoint in sorted(samples):
        print(f"{endpoint} {statistics.fmean(samples[endpoint]):.2f}")
    print(f"rejected {rejected} of {total}")
    return 0


if __name__ == "__main__":
    raise SystemExit(run_operands(sys.argv[1:]))
