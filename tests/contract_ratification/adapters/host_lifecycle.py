"""Host sketches for finalization (INV-FIN-1 and FINAL-1 to FINAL-6).

A host sketch is a host-side driver that models lifecycle phases without
starting a real process. This module provides the chosen `OrderedDriver` and
the rejected `EndInFinally` driver consumed by
`tests/test_contract_lifecycle.py` against
`tests/data/lifecycle_outcomes.json`; each exposes the
`ports.LifecycleDriver` shape and returns a `ports.LifecycleOutcome` for a
`ports.LifecycleScript`.
"""

from contract_ratification import ports

_RECORD_FAILURES = (
    ("input_fails_at", "input"),
    ("predicate_fails_at", "predicate"),
    ("guard_fails_at", "guard"),
    ("adapter_fails_at", "adapter"),
    ("action_fails_at", "action"),
    ("suppresses_at", "suppression"),
    ("unwinds_at", "unwinding"),
)

# Input failure happens before the reader delivers the record; the other
# record-phase failures happen after delivery and therefore count in NR.
_PRE_DELIVERY_FAILURES = frozenset({"input"})


def _initialization(status: int, failure: str) -> ports.LifecycleOutcome:
    """Return an initialization failure or terminating start outcome.

    Returns
    -------
    ports.LifecycleOutcome
    """
    return ports.LifecycleOutcome(
        "initialization",
        end_ran=False,
        records=0,
        status=status,
        failure=failure,
    )


def _startup(script: ports.LifecycleScript) -> ports.LifecycleOutcome | None:
    """Run usage, parsing, and initialization checks.

    Returns
    -------
    ports.LifecycleOutcome | None
    """
    for is_failure, failure in (
        (script.usage_fails, "usage"),
        (script.static_fails, "static"),
    ):
        if is_failure:
            return ports.LifecycleOutcome(
                "usage", end_ran=False, records=0, status=2, failure=failure
            )
    if any((script.preamble_fails, script.start_fails)):
        return _initialization(1, "initialization")
    if script.start_sysexit is not None:
        return _initialization(script.start_sysexit, "none")
    if script.invalid_fs:
        return _initialization(1, "initialization")
    return None


def _failure_at(script: ports.LifecycleScript, record: int) -> str | None:
    """Return the record-phase failure category for one record, if any.

    Returns
    -------
    str | None
    """
    for attribute, kind in _RECORD_FAILURES:
        if getattr(script, attribute) == record:
            return kind
    return None


def _end(script: ports.LifecycleScript, delivered: int) -> ports.LifecycleOutcome:
    """Run the end: section once and report its outcome.

    Returns
    -------
    ports.LifecycleOutcome
    """
    if script.end_fails:
        return ports.LifecycleOutcome(
            "end", end_ran=True, records=delivered, status=1, failure="end"
        )
    status = script.end_sysexit if script.end_sysexit is not None else 0
    return ports.LifecycleOutcome(
        "end", end_ran=True, records=delivered, status=status, failure="none"
    )


class _Driver:
    """Shared lifecycle driver parameterized by end-on-failure behaviour."""

    runs_end_in_finally: bool = False

    def outcome(self, script: ports.LifecycleScript) -> ports.LifecycleOutcome:
        """Run the script under the driver's ordering rules.

        Returns
        -------
        ports.LifecycleOutcome
        """
        startup = _startup(script)
        if startup is not None:
            return startup
        delivered = 0
        for record in range(1, script.records + 1):
            terminal, delivered = self._process_record(script, record, delivered)
            if terminal is not None:
                return terminal
        return _end(script, delivered)

    def _process_record(
        self, script: ports.LifecycleScript, record: int, delivered: int
    ) -> tuple[ports.LifecycleOutcome | None, int]:
        """Return a terminal outcome for one record, or ``None`` to continue.

        Returns
        -------
        tuple[ports.LifecycleOutcome | None, int]
            The terminal outcome, if any, and the updated delivered count.
        """
        failure = _failure_at(script, record)
        if failure is not None and failure in _PRE_DELIVERY_FAILURES:
            return self._record_failure(script, failure, delivered), delivered
        delivered += 1
        if failure is not None:
            return self._record_failure(script, failure, delivered), delivered
        if script.rule_sysexit is not None and script.rule_sysexit_at == record:
            return self._rule_sysexit_outcome(script.rule_sysexit, delivered), delivered
        if script.exit_at == record:
            return _end(script, delivered), delivered
        return None, delivered

    def _rule_sysexit_outcome(
        self, status: int, delivered: int
    ) -> ports.LifecycleOutcome:
        """Return the outcome of a rule-level ``SystemExit``.

        Returns
        -------
        ports.LifecycleOutcome
        """
        return ports.LifecycleOutcome(
            "record",
            end_ran=self.runs_end_in_finally,
            records=delivered,
            status=status,
            failure="none",
        )

    def _record_failure(
        self, script: ports.LifecycleScript, failure: str, delivered: int
    ) -> ports.LifecycleOutcome:
        """Return a record failure, running end: only in the rejected driver.

        Returns
        -------
        ports.LifecycleOutcome
        """
        if self.runs_end_in_finally:
            _end(script, delivered)
        return ports.LifecycleOutcome(
            "record",
            end_ran=self.runs_end_in_finally,
            records=delivered,
            status=1,
            failure=failure,
        )


class OrderedDriver(_Driver):
    """Chosen strategy: end: runs only after EOF or successful pokie exit."""


class EndInFinally(_Driver):
    """Rejected strategy: a try/finally around the record loop runs end: on failure."""

    runs_end_in_finally = True
