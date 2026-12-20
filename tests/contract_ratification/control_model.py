"""Pure unwinding model for one rule action (INV-CTL-1).

Shapes are structured values, never pokie source text. `UnwindModel.trace`
is the reference trace that the chosen host adapter must equal.
"""

import dataclasses
import enum

LOOP_ITERATIONS = 2
"""How many times a generated `for` or `while` loop runs."""


class JumpKind(enum.StrEnum):
    """A control-transfer statement placed in a shape."""

    NEXT = "next"
    EXIT = "exit"
    BREAK = "break"
    CONTINUE = "continue"


@dataclasses.dataclass(frozen=True, slots=True)
class Jump:
    """One control-transfer statement."""

    kind: JumpKind


@dataclasses.dataclass(frozen=True, slots=True)
class Pass:
    """An ordinary statement that does nothing observable."""


@dataclasses.dataclass(frozen=True, slots=True)
class For:
    """A generated-count `for` loop whose body contains the jump."""

    body: Shape


@dataclasses.dataclass(frozen=True, slots=True)
class While:
    """A counter `while` loop whose body contains the jump."""

    body: Shape


@dataclasses.dataclass(frozen=True, slots=True)
class TryFinally:
    """A `try`/`finally` whose body contains the jump."""

    body: Shape
    final: Shape = Pass()


@dataclasses.dataclass(frozen=True, slots=True)
class TryExceptException:
    """A `try`/`except Exception` whose body contains the jump.

    When `raises` is true the jump sits inside the `except` handler, which is
    generated only when the try suite raises. Otherwise the jump sits inside
    the try suite.
    """

    body: Shape
    raises: bool = False


@dataclasses.dataclass(frozen=True, slots=True)
class With:
    """A non-suppressing context manager whose body contains the jump."""

    body: Shape


@dataclasses.dataclass(frozen=True, slots=True)
class IfRecord:
    """A guard `if NR == record` around the jump."""

    record: int
    body: Shape


type Shape = (
    Jump | Pass | For | While | TryFinally | TryExceptException | With | IfRecord
)
type Compound = For | While | TryFinally | TryExceptException | With | IfRecord
type TraceEntry = str | tuple[str, str]
type Trace = tuple[TraceEntry, ...]


def child_path(path: str, branch: str) -> str:
    """Return the unique trace path of a child construct.

    Parameters
    ----------
    path : str
        The parent construct's path.
    branch : str
        The branch name, ``b`` for a body or ``f`` for a `finally`.

    Returns
    -------
    str
        The child path, such as ``0.b``.
    """
    return f"{path}.{branch}"


@dataclasses.dataclass(frozen=True, slots=True)
class UnwindModel:
    """Pure reference semantics for unwinding one action shape.

    Attributes
    ----------
    loop_iterations : int
        How many times each generated loop runs.
    """

    loop_iterations: int = LOOP_ITERATIONS

    def trace(self, shape: Shape, records: tuple[int, ...]) -> Trace:
        """Return the reference trace for a shape and record sequence.

        Parameters
        ----------
        shape : Shape
            The rule action shape, containing one jump.
        records : tuple[int, ...]
            The record numbers the driver delivers.

        Returns
        -------
        Trace
            The ordered trace entries.
        """
        events: list[TraceEntry] = []
        for record in records:
            events.append(f"rule1:{record}")
            outcome = self._run(shape, record, "0", events)
            if outcome is JumpKind.NEXT:
                continue
            if outcome is JumpKind.EXIT:
                break
            events.append(f"rule2:{record}")
        return tuple(events)

    def _run(
        self, shape: Shape, record: int, path: str, events: list[TraceEntry]
    ) -> JumpKind | None:
        """Run one shape node and return the jump it propagates.

        Returns
        -------
        JumpKind | None
            A propagated `NEXT`, `EXIT`, `BREAK`, or `CONTINUE`, or `None`.
        """
        match shape:
            case Jump(kind=kind):
                outcome = kind
            case Pass():
                outcome = None
            case IfRecord(record=wanted, body=body):
                outcome = (
                    self._run(body, record, child_path(path, "b"), events)
                    if record == wanted
                    else None
                )
            case _:
                outcome = self._run_compound(shape, record, path, events)
        return outcome

    def _run_compound(
        self, shape: Shape, record: int, path: str, events: list[TraceEntry]
    ) -> JumpKind | None:
        """Run a loop, `try`, or `with`, returning the jump it propagates.

        Returns
        -------
        JumpKind | None
            The propagated jump, or `None`.

        Raises
        ------
        TypeError
            If the shape is not a loop, `try`, or `with`.
        """
        match shape:
            case For(body=body) | While(body=body):
                return self._run_loop(body, record, child_path(path, "b"), events)
            case TryFinally(body=body, final=final):
                outcome = self._run(body, record, child_path(path, "b"), events)
                events.append(f"finally:{path}")
                final_outcome = self._run(final, record, child_path(path, "f"), events)
                return outcome if final_outcome is None else final_outcome
            case TryExceptException(body=body):
                return self._run(body, record, child_path(path, "b"), events)
            case With(body=body):
                outcome = self._run(body, record, child_path(path, "b"), events)
                events.append(f"exit:{path}")
                return outcome
            case _:
                message = f"not a compound shape: {shape!r}"
                raise TypeError(message)

    def _run_loop(
        self, body: Shape, record: int, path: str, events: list[TraceEntry]
    ) -> JumpKind | None:
        """Run a loop body, absorbing user `break` and `continue`.

        Returns
        -------
        JumpKind | None
            `NEXT` or `EXIT` to propagate, or `None` when the loop completes.
        """
        for _ in range(self.loop_iterations):
            outcome = self._run(body, record, path, events)
            if outcome is JumpKind.BREAK:
                return None
            if outcome is not None and outcome is not JumpKind.CONTINUE:
                return outcome
        return None
