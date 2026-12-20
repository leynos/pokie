# Architectural decision record (ADR) 0002: Preserve one program scope and ordered lifecycle

## Status

Accepted (2026-12-11): one `__main__` module compiled as one unit;
`BaseException` control signals with runtime suppression detection;
commit-after-guard bindings; `end:` only after EOF or `exit`. The project owner
accepted the plan and every recommended decision on 2026-12-11 at
<https://github.com/leynos/pokie/pull/39#issuecomment-7637824732>; the contract
register records that acceptance.

## Date

2026-12-20.

## Context and problem statement

Record actions share accumulators and import Python libraries. Separate frames
require explicit synchronization, while wrapping the program in a function
changes global name lookup. The `next` and `exit` constructs must cross nested
user loops without changing ordinary Python `break` and `continue`. Case
pattern attempts must not leave rejected names visible, and a failing run must
not publish partial aggregates as complete results. The semantic job corpus and
contract probes supply counterexamples for these choices.

## Decision drivers

- Preserve ordinary Python module semantics for imports, definitions, and
  library reuse (terms-of-reference G4).
- Keep accumulators and definitions visible across records and lifecycle
  blocks without synchronization.
- Make rejected pattern attempts and failing runs observable and safe
  (terms-of-reference G2 and G5).
- Keep control transfer composable with Python `finally` and context managers.
- Avoid host-dependent surprises where Python's default behaviour would
  weaken the contract.

## Options considered

### Per-rule frames

Running each rule in its own frame fragments persistent state and requires
explicit synchronization for accumulators.

### One generated function

One generated function reduces frame creation but makes imports and definitions
local unless explicitly promoted, changing ordinary Python scope rules.

### Direct `break` and `continue`

These cannot represent record control inside nested user loops: a generated
record loop would capture a user's bare `break` and stop all input.

### Unconditional `end:` after errors

Running `end:` after a failure risks publishing partial aggregates as complete
results.

### Tentative bindings with rollback

Binding candidate names directly and restoring old values after rejection
exposes candidates to guards and helpers, breaks when prior bindings are
absent, and cannot undo external side effects. Withholding candidates until
acceptance keeps transaction boundaries explicit.

### Signals derived from `Exception`

Signals derived from `Exception` can be swallowed by ordinary exception
handling and `contextlib.suppress(Exception)`. Deriving them from
`BaseException` avoids that ordinary path, at the cost of remaining observable
to broad `BaseException` handlers.

### Chosen direction

Use one module-like program namespace, one compilation unit, private candidate
bindings committed after guard acceptance, compiler-owned `BaseException`
signals, and conditional finalization. The decision index below records each
component decision.

## Decision outcome / proposed direction

### Program scope and structure

- **SCOPE-1:** The program namespace is a module object installed as
  `sys.modules["__main__"]`, with `__spec__` and `__loader__` `None`,
  `__builtins__` the builtins module, and no `__file__`.
- **SCOPE-2:** A program is one compilation unit; `from __future__` imports
  appear only at the start of the preamble and apply to every section and the
  generated record loop.
- **SCOPE-3:** The preamble is any Python suite, run once after static
  validation and before `start:`; a top-level statement after the first
  lifecycle block or rule is a static error.
- **SCOPE-4:** At section level, `return`, `yield`, `await`, `async for`,
  `async with`, and `nonlocal` are static errors; `global` is permitted.
- **SCOPE-5:** Reserved names are the `__pokie_` prefix, `NR`, `NF`, `FNR`,
  `FILENAME`, `FIELDS`, `MATCH`, `next`, `exit`, `quit`, and `FS`, except that
  `FS` may be assigned in the preamble or `start:`.
- **SCOPE-6:** Definitions inside rule actions run again for each record; a
  class redefined per record fails pickle identity checks for earlier instances.
- **SCOPE-7:** `sys.argv` is `[PROGRAM, *operands]` where `PROGRAM` is the
  program file path or `-c`; `sys.path[0]` is the program file directory, or
  the current directory for inline programs.

### Control transfer

- **CONTROL-1:** `next` and `exit` are statements valid only as a whole simple
  statement in a rule action; any call whose callee is the bare name `exit` or
  `quit` is a static error.
- **CONTROL-2:** `next` and `exit` lower to compiler-owned signals deriving
  from `BaseException`, caught only by generated handlers; every enclosing
  `finally` and `__exit__` runs once, innermost first.
- **CONTROL-3:** Signal suppression is detected at runtime by a pending-signal
  flag (an action failure) and linted statically for bare `except`,
  `BaseException` handlers, and `finally` `break` or `continue`.
- **CONTROL-4:** `next` and `exit` are static errors in the preamble, `start:`,
  `end:`, and nested `def`, `lambda`, or `class` bodies; `exit` in `start:` is
  rejected.
- **CONTROL-5:** `break` and `continue` in an action are valid only inside a
  user-written loop and are otherwise static errors.
- **CONTROL-6:** An `Exception` raised while a signal unwinds replaces the
  signal and is an action failure; `SystemExit` and `KeyboardInterrupt` keep
  host semantics.

### Binding visibility

- **BIND-1:** Candidate bindings stay private until pattern and guard succeed;
  the first accepted case commits all its names at once; rejected attempts
  leave the namespace unchanged.
- **BIND-2:** A guard evaluates with candidates as local parameters and the
  program namespace as globals; helpers called from a guard see committed
  program state.
- **BIND-3:** An assignment expression anywhere in a guard, including nested
  comprehensions and lambdas, is a static error.
- **BIND-4:** Guards may read the current record's record-scoped names
  (INPUT-8), including `MATCH` in regex rules.
- **BIND-5:** Generator expressions and lambdas capture the record current when
  created; lazily evaluated nested scopes reject record-scoped names
  statically; eagerly evaluated positions may read them.
- **BIND-6:** `MATCH` exists only within a regex rule (its guards and action)
  and is a static error in expression rules; the runtime unbinds it when the
  rule finishes.
- **BIND-7:** Accepted bindings persist until rebound, as Python loop
  variables do; a name bound only by an earlier record's case keeps its value.

### Finalization

- **FINAL-1:** Initialization is running the preamble, `start:`, and `FS`
  validation; `end:` runs once after EOF or pokie `exit` if and only if
  initialization succeeded, including on empty input.
- **FINAL-2:** Any initialization, input, predicate, guard, adapter, action,
  suppression, or unwinding failure skips `end:` with status 1; the driver
  flushes standard output before the diagnostic, which names span, section,
  operand, line, `NR`, and that `end:` was not run.
- **FINAL-3:** A failure in `end:` gives status 1 and is not retried.
- **FINAL-4:** `SystemExit` and `KeyboardInterrupt` keep host semantics in
  every section; `sys.exit(n)` from a rule ends with status `n` without `end:`,
  and as the last statement of `end:` reports a status after the summary.
- **FINAL-5:** No hook spans the lifecycle, and pokie does not close resources
  opened by user code. User code must arrange cleanup of its own resources, for
  example with context managers, `ExitStack`, or `atexit`; `end:` closes a
  resource only when user code closes it there. Interpreter finalization is
  only a fallback, not a cleanup guarantee. Driver-owned operands are closed
  before `end:` under INPUT-9.
- **FINAL-6:** Broken pipes on standard output use the default `SIGPIPE`
  disposition (POSIX); the process ends silently and `end:` does not finish;
  the exact shell status is decided by tasks 2.2.2 and 2.2.3.

Input ownership is decided separately in
[ADR 0005](adr-0005-give-the-record-reader-sole-ownership-of-input.md).

## Goals and non-goals

- Goals: persistent Python module state, explicit binding transactions,
  composable control transfer, and predictable finalization.
- Non-goals: lifecycle-spanning cleanup hooks, resource containment, or
  hiding compiler internals from Python introspection.

## Known risks and limitations

- Context managers and `finally` blocks observe control signals and may commit
  or roll back their own work; external side effects are not undone.
- `multiprocessing` `fork` pools can use a pokie `__main__`; `spawn` and
  `forkserver` start methods cannot import it as a module (CX-26).
- Broad `BaseException` handlers, aliases, shadowing, and computed handler
  types can suppress control signals. The runtime pending-signal check turns
  suppression into an action failure, and static lint reports known forms
  (CONTROL-3).
- `globals()` and module introspection can observe or mutate generated names;
  reserved-name hygiene is not an isolation boundary.
- Accepted bindings persist until rebound, so a name bound only by an earlier
  record keeps its stale value after a later rejection (BIND-7).
- Control-transfer and finalization residuals remain for later tasks:
  `SIGPIPE` shell status is settled by 2.2.2 and 2.2.3 (FINAL-6), and record
  scopes captured by lazy nested scopes are restricted (BIND-5).
- Host `SystemExit` and `KeyboardInterrupt` behaviour is retained rather than
  wrapped in `end:` (FINAL-4).

## Architectural rationale

One module object matches Python's own execution model, so library imports,
pickling, and ordinary definitions work as users expect. Commit-after-guard
bindings make pattern rejection local and testable, while `BaseException`
signals let `finally` and context managers participate in unwinding.
Conditional finalization ensures a failing run does not masquerade as complete,
aligning with the observable-failures goal.

## References

- [Decision register](../decision-register.md) and
  [contract register](../../tests/contract_ratification/register.toml).
- [Technical design](../pokie-design.md) §§3–5.
- [ADR 0005](adr-0005-give-the-record-reader-sole-ownership-of-input.md).
