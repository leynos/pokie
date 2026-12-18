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
    ("broken_pipe_at", "broken-pipe"),
    ("predicate_fails_at", "predicate"),
    ("guard_fails_at", "guard"),
    ("adapter_fails_at", "adapter"),
    ("action_fails_at", "action"),
    ("suppresses_at", "suppression"),
    ("unwinds_at", "unwinding"),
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
    if any((script.preamble_fails, script.start_fails, script.invalid_fs)):
        return ports.LifecycleOutcome(
            "initialization",
            end_ran=False,
            records=0,
            status=1,
            failure="initialization",
        )
    if script.start_sysexit is not None:
        return ports.LifecycleOutcome(
            "initialization",
            end_ran=False,
            records=0,
            status=script.start_sysexit,
            failure="none",
        )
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
            failure = _failure_at(script, record)
            if failure is not None:
                return self._record_failure(script, failure, delivered)
            if script.rule_sysexit is not None and script.rule_sysexit_at == record:
                return ports.LifecycleOutcome(
                    "record",
                    end_ran=self.runs_end_in_finally,
                    records=delivered,
                    status=script.rule_sysexit,
                    failure="none",
                )
            delivered += 1
            if script.exit_at == record:
                return _end(script, delivered)
        return _end(script, delivered)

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
