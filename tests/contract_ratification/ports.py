"""Ports the register domain depends on, and the adapters that satisfy them."""

import dataclasses
import typing as typ

if typ.TYPE_CHECKING:  # pragma: no cover - type-checking imports only.
    import pathlib

    from job_corpus import model as corpus_model

    from contract_ratification import control_model, model


class RegisterLoader(typ.Protocol):
    """Decodes one register document supplied as text.

    The repository and fixture registers both come through this port, so the
    domain never parses TOML itself.
    """

    def load(
        self, document_text: str, relative: pathlib.PurePosixPath
    ) -> model.Register:
        """Load one register document.

        Parameters
        ----------
        document_text : str
            The document's text, already decoded.
        relative : pathlib.PurePosixPath
            The file's path relative to the repository root.

        Returns
        -------
        model.Register
            The decoded register.
        """


class ProbeRunner(typ.Protocol):
    """Runs one declared subprocess probe and reports what it did."""

    def run(self, probe: model.Probe) -> corpus_model.ObservedOutcome:
        """Run one probe.

        Parameters
        ----------
        probe : model.Probe
            The declared probe, including its script, arguments, and input.

        Returns
        -------
        corpus_model.ObservedOutcome
            The captured output, status, and timeout flag.
        """


class UnwindSemantics(typ.Protocol):
    """Traces one rule action's control transfers over a record sequence."""

    def trace(
        self, shape: control_model.Shape, records: tuple[int, ...]
    ) -> control_model.Trace:
        """Trace the action shape.

        Parameters
        ----------
        shape : control_model.Shape
            The action shape, containing one jump.
        records : tuple[int, ...]
            The record numbers the driver delivers.

        Returns
        -------
        control_model.Trace
            The ordered trace entries.
        """


@dataclasses.dataclass(frozen=True, slots=True)
class BindingConst:
    """A guard that is always true or always false."""

    value: bool


@dataclasses.dataclass(frozen=True, slots=True)
class BindingCompare:
    """A guard comparing two candidate or global names."""

    left: str
    operator: str
    right: str


@dataclasses.dataclass(frozen=True, slots=True)
class BindingHelper:
    """A guard calling a helper with a candidate, reading committed globals."""

    name: str


type BindingGuard = BindingConst | BindingCompare | BindingHelper
"""One real guard expression over candidates and globals."""

type Namespace = dict[str, object]
"""A program namespace mapping names to values."""


@dataclasses.dataclass(frozen=True, slots=True)
class BindingCase:
    """One sequence pattern with capture names and a guard."""

    names: tuple[str, ...]
    guard: BindingGuard


class BindingSemantics(typ.Protocol):
    """Applies an ordered list of guarded cases to a program namespace."""

    def namespace_after(
        self,
        prior: Namespace,
        subject: tuple[object, ...],
        cases: tuple[BindingCase, ...],
    ) -> Namespace:
        """Return the namespace after applying the cases to the subject.

        Parameters
        ----------
        prior : Namespace
            The namespace before the cases run.
        subject : tuple[object, ...]
            The tuple whose length decides which patterns match.
        cases : tuple[BindingCase, ...]
            The ordered cases to try.

        Returns
        -------
        Namespace
            The namespace after the first accepted case commits.
        """


@dataclasses.dataclass(frozen=True, slots=True)
class RecordFailure:
    """Where and why decoding an operand failed."""

    operand: str
    line: int
    nr: int
    message: str


@dataclasses.dataclass(frozen=True, slots=True)
class Records:
    """The complete records delivered before EOF or a decoding failure."""

    records: tuple[str, ...]
    failure: RecordFailure | None = None


class RecordSource(typ.Protocol):
    """Decodes one operand's bytes and splits them into records."""

    def records(self, data: bytes, encoding: str = "utf-8") -> Records:
        """Decode and split one operand.

        Parameters
        ----------
        data : bytes
            The raw operand bytes.
        encoding : str
            The operand's strict decoding encoding.

        Returns
        -------
        Records
            The complete records and any decoding failure.
        """


@dataclasses.dataclass(frozen=True, slots=True)
class LifecycleScript:
    """Finite section outcomes and record events for one lifecycle run."""

    usage_fails: bool = False
    static_fails: bool = False
    preamble_fails: bool = False
    start_fails: bool = False
    start_sysexit: int | None = None
    invalid_fs: bool = False
    records: int = 0
    input_fails_at: int = 0
    broken_pipe_at: int = 0
    predicate_fails_at: int = 0
    guard_fails_at: int = 0
    adapter_fails_at: int = 0
    action_fails_at: int = 0
    suppresses_at: int = 0
    unwinds_at: int = 0
    rule_sysexit: int | None = None
    rule_sysexit_at: int = 0
    exit_at: int = 0
    end_fails: bool = False
    end_sysexit: int | None = None


@dataclasses.dataclass(frozen=True, slots=True)
class LifecycleOutcome:
    """What a driver observed after one lifecycle script."""

    phase: str
    end_ran: bool
    records: int
    status: int
    failure: str


class LifecycleDriver(typ.Protocol):
    """Runs one finite lifecycle script and reports its outcome."""

    def outcome(self, script: LifecycleScript) -> LifecycleOutcome:
        """Run one lifecycle script.

        Parameters
        ----------
        script : LifecycleScript
            The section results and record events to run.

        Returns
        -------
        LifecycleOutcome
            The end: status, delivered count, status, and failure category.
        """
