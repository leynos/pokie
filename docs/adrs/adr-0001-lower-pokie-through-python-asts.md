# ADR 0001: Lower pokie through Python ASTs

## Status

Accepted (2026-12-17): lower a validated pokie IR to Python ASTs and execute
through CPython. The project owner accepted this decision and its lowering
constraints; the contract register records accepted owner verdicts for the five
decision areas, dated 2026-12-11, at
<https://github.com/leynos/pokie/pull/39#issuecomment-7637824732>.

## Date

2026-12-17.

## Context and problem statement

Pokie adds record rules and semantic capture patterns to Python-shaped
programs. Python library reuse is part of the product concept. A bespoke
execution engine would create additional compatibility obligations before the
language demonstrates value.

## Options considered

The comparison in `docs/pokie-design.md` §2 covers Python source templates, AST
lowering, a Rust state machine, and RustPython execution.

## Proposed direction

Implement the initial compiler in Python. Preserve pokie constructs in an
explicit IR, lower validated IR to Python ASTs, and compile/execute through
CPython. Python documents AST compilation into code objects.[^1]

The owner accepted these lowering constraints, and the contract register
records them as accepted decisions:

- SCOPE-1: the program namespace is a module object installed as
  `sys.modules["__main__"]`, rather than a plain dictionary.
- SCOPE-2: the program is one compilation unit, so one `from __future__`
  import applies to every section and generated helper.
- BIND-1: case bindings stay private until the pattern and guard succeed;
  the lowering must not let Python's native `match` bind program names directly.
- BIND-5: generator expressions and lambdas capture the record that was
  current when they were created; lazily evaluated nested scopes reject
  record-scoped names statically.
- CONTROL-2: `next` and `exit` lower to compiler-owned signals deriving from
  `BaseException`, not `Exception`, caught only by generated handlers.
- CONTROL-3: a pending-signal record detects any suppression of those
  signals at runtime.

## Consequences

The compiler owns lexical boundaries, binding analysis, generated-name hygiene,
and source maps. CPython owns ordinary execution and imports. This saves
implementing Python semantics, but does not eliminate pokie's semantic
verification obligations. Native acceleration requires profiles and equivalence
evidence; the runtime version matrix requires a separate distribution decision.

[^1]: [Python AST documentation](https://docs.python.org/3.14/library/ast.html),
    accessed 2026-10-09.
