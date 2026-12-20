"""Host evidence for finalization (INV-FIN-1 and FINAL-1 to FINAL-6).

Drives the lifecycle host sketches in
`contract_ratification.adapters.host_lifecycle` against the 25-row table in
`tests/data/lifecycle_outcomes.json`. The tests check the chosen
`OrderedDriver` and the rejected `EndInFinally` driver, including partial
records and failure phases.
"""

import dataclasses
import json
import pathlib

import pytest
from contract_ratification import ports
from contract_ratification.adapters import host_lifecycle

REPOSITORY_ROOT = pathlib.Path(__file__).resolve().parents[1]
"""The checkout root, where the lifecycle outcome table lives."""


@dataclasses.dataclass(frozen=True, slots=True)
class LifecycleRow:
    """One row of `tests/data/lifecycle_outcomes.json`."""

    name: str
    script: ports.LifecycleScript
    phase: str
    end_ran: bool
    records: int
    status: int
    failure: str
    table_line: int


def _load_rows() -> list[LifecycleRow]:
    """Load and type the lifecycle outcome table.

    Returns
    -------
    list[LifecycleRow]
    """
    raw = json.loads(
        (REPOSITORY_ROOT / "tests/data/lifecycle_outcomes.json").read_text(
            encoding="utf-8"
        )
    )
    return [
        LifecycleRow(
            name=item["name"],
            script=ports.LifecycleScript(**item["script"]),
            phase=item["phase"],
            end_ran=item["end_ran"],
            records=item["records"],
            status=item["status"],
            failure=item["failure"],
            table_line=item["table_line"],
        )
        for item in raw
    ]


ROWS = _load_rows()
ROW_IDS = [row.name for row in ROWS]


def _expected(row: LifecycleRow) -> ports.LifecycleOutcome:
    """Return the expected outcome recorded by one row.

    Returns
    -------
    ports.LifecycleOutcome
    """
    return ports.LifecycleOutcome(
        phase=row.phase,
        end_ran=row.end_ran,
        records=row.records,
        status=row.status,
        failure=row.failure,
    )


@pytest.mark.parametrize("row", ROWS, ids=ROW_IDS)
def test_lifecycle_outcomes_match_table(row: LifecycleRow) -> None:
    """The chosen driver matches every outcome class in the table."""
    actual = host_lifecycle.OrderedDriver().outcome(row.script)
    expected = _expected(row)
    why = f"{row.name}: expected={expected!r} actual={actual!r}"
    assert actual == expected, why


def test_start_sysexit_precedes_fs_validation() -> None:
    """A terminating start: keeps its status before FS validation runs."""
    script = ports.LifecycleScript(start_sysexit=3, invalid_fs=True)
    actual = host_lifecycle.OrderedDriver().outcome(script)
    expected = ports.LifecycleOutcome(
        phase="initialization",
        end_ran=False,
        records=0,
        status=3,
        failure="none",
    )
    why = f"start SystemExit must precede FS validation: {actual!r}"
    assert actual == expected, why


def test_end_in_finally_driver_publishes_partial_results() -> None:
    """The rejected driver runs end: after record-phase failures and never before."""
    driver = host_lifecycle.EndInFinally()
    failures = [row for row in ROWS if row.phase == "record" and row.failure != "none"]
    why = "EndInFinally must run end: and disagree for every record-phase failure"
    assert failures, "the table must contain record-phase failure rows"
    for row in failures:
        actual = driver.outcome(row.script)
        assert actual.end_ran is True, f"{row.name}: {actual!r}"
        assert actual != _expected(row), f"{why}: {row.name}: {actual!r}"
    startup = [row for row in ROWS if row.phase in {"initialization", "usage"}]
    assert startup, "the table must contain initialization and usage rows"
    for row in startup:
        actual = driver.outcome(row.script)
        expected = _expected(row)
        assert actual == expected, f"{row.name}: {actual!r} != {expected!r}"


def test_lifecycle_rows_cite_table_two_lines() -> None:
    """Every row names the design-contracts line it derives from."""
    lines = (
        (REPOSITORY_ROOT / "docs/design-contracts.md")
        .read_text(encoding="utf-8")
        .splitlines()
    )
    why = "every row must cite a non-empty documented outcome line"
    for row in ROWS:
        line = lines[row.table_line - 1]
        assert line.strip(), f"{row.name} cites line {row.table_line}: {line!r}"
        assert row.table_line in {148, 149, 151, 152, 153}, why
    covered = {row.table_line for row in ROWS}
    assert {148, 149, 151, 152, 153} <= covered, f"Table 2 rows missing: {covered}"
