# pokie design contracts

Status: ratified v0.2 (2026-12-11). Updated: 2026-12-20. Audience: implementers
and design reviewers.

These structured artefacts precede the prose design in `docs/pokie-design.md`.
They are the canonical interface shapes for the ratified first-release
contract; implementation must either conform or update the design and relevant
ADR. They are specifications, not executable package APIs.

## 1. Representative language contract

This proposed pokie program collects users by valid identifier, counts rejected
identifiers, and uses a Python collection. The `int` pattern is a registered
coercion adapter. `uid` becomes an integer only in an accepted case.

```text
from collections import Counter

start:
    users = {}
    rejected = Counter()

when /user=(\w+) uid=(\S+)/:
    case name, int(uid) if uid >= 0:
        users[uid] = name
    case name, bad_uid:
        rejected[bad_uid] += 1

end:
    print(len(users), sum(rejected.values()))
```

For input `user=ada uid=42`, `user=lin uid=no`, and `user=sam uid=-1`, each on
its own line, expected standard output is `1 2` followed by a newline. Rejected
candidate bindings must not overwrite existing values.

## 2. IR envelope

Coordinates use one-based lines and zero-based UTF-8 byte columns, with an
exclusive end. Adapters are resolved against a compile-time registry. Python
fragments retain source spans and parsed Python ASTs; this notation describes
types without selecting a serialization format.

```text
Span(source_id, start_line, start_byte, end_line, end_byte)
Program(preamble: PythonSuite, start: PythonSuite?,
        rules: list[Rule], end: PythonSuite?, span: Span)
Rule(predicate: Predicate, action: PythonSuite | CaseSuite, span: Span)
Predicate = Regex(source: str, flags: int) | Expression(PythonExpr)
CaseSuite(cases: list[Case])
Case(pattern: Pattern, guard: PythonExpr?, body: PythonSuite, span: Span)
Pattern = Bind(name) | Wildcard | Literal(value) | Sequence(items, star?)
        | Mapping(entries, rest?) | Alternative(items) | As(item, name)
        | Class(target, positional, keywords) | Adapter(adapter_id, inner)
Control = NextRecord(span) | ExitProgram(span)
```

Each pattern node also carries a span. `Control` nodes can occur only as a
whole simple statement in a rule action, including nested loops within it, and
never in nested function or class definitions, the preamble, `start:`, or
`end:` (CONTROL-4; see
[ADR 0002](adrs/adr-0002-preserve-one-program-scope-and-ordered-lifecycle.md)).
Ordinary Python nodes remain opaque except where lexical substitutions, binding
analysis, or control-transfer validation require inspection. Canonical capture
view selection is recursive: unwrap `As` patterns; for an `Alternative`, derive
each branch's view recursively and require all branches to agree; a mapping
root selects named groups, and any other root selects the positional tuple.
Mixed named and positional alternatives are rejected during static validation.
Alternatives must also bind the same names. For example, this proposed case
uses the named capture mapping:

```text
case {"kind": "a", "value": x} | {"kind": "b", "value": x}:
```

An alternative such as `{"kind": "a", "value": x} | ("b", x)` is rejected
because its branches require different capture views. There is no implicit
singleton unwrapping: `case int(n),:` matches one captured string through a
one-element sequence, whereas `case captures:` binds the tuple.

## 3. Adapter result and registration

```text
AdapterId = a stable registry key within one compiled program
Result[T] = Match(value: T) | NoMatch
attempt(adapter_id: AdapterId, subject: object) -> Result[object]
register(name: str, operation: Callable[[object], Result[object]]) -> AdapterId
```

`Match(None)`, `Match(False)`, and `Match(0)` are successes. `NoMatch` is a
dedicated singleton/tag, never a false-like success value. An adapter matches
one subject; its returned value is recursively matched against its inner
pattern. Failed inner matching discards that case's bindings.

The registry freezes before compilation. Duplicate registrations fail.
Qualified and unqualified adapter names are resolved explicitly; a registered
name takes adapter precedence only in pattern position. Unregistered
callable-shaped patterns retain Python class-pattern meaning. Expression calls
such as `int(text)` remain ordinary Python calls.

Initial built-in adapter candidates are:

| Name     | Accepted subject                                                           | Successful value | Rejection                                       |
| -------- | -------------------------------------------------------------------------- | ---------------- | ----------------------------------------------- |
| `digits` | Non-empty string of ASCII `0` through `9`                                  | Original string  | Other strings or types                          |
| `hexstr` | Non-empty string of ASCII hexadecimal characters, without prefix or spaces | Original string  | Other strings or types; odd lengths are allowed |
| `int`    | String accepted by Python `int(subject, 10)`                               | Python integer   | Non-string or documented conversion rejection   |
| `float`  | String accepted by Python `float(subject)`                                 | Python float     | Non-string or documented conversion rejection   |

Table 1: Proposed initial adapter catalogue.

The numeric adapters deliberately inherit Python's whitespace, sign, digit, and
floating-point rules; `float` is not a finite-number validator. Conversion
wrappers catch only the conversion's documented rejection exceptions, including
integer string-conversion limits where applicable. Unexpected exceptions
propagate. Users can build narrower adapters.

User registration syntax and discovery remain open; an implementation spike
must select a pre-compilation mechanism before custom adapters ship. The chat's
`@pattern` example is a candidate, not an implemented decorator.

## 4. Ratified CLI contract

```text
pokie [--encoding NAME] [-F SEPARATOR] PROGRAM [INPUT ...]
pokie [--encoding NAME] [-F SEPARATOR] -f PROGRAM_FILE [INPUT ...]
pokie --help
pokie --version
```

Exactly one program source is required. If no input operands are present and
the program reads input, the program reads standard input; `-` selects it
explicitly, at most once. Other operands name files read sequentially. Operands
supplied to a program with no rules and no `end:` are a usage error (INPUT-6).
Program files use UTF-8; input defaults to UTF-8 with strict incremental
decoding. Standard output contains only user output. Diagnostics use standard
error and identify source spans or input filename or record number.

`-F` is a usage argument; it processes `\t` and `\\`. An empty separator, or a
separator longer than one character that contains a regex metacharacter, is a
usage error with status 2 and a hint that separators are literal (INPUT-7). It
establishes the initial `FS`; the preamble or `start:` may override it before
input opens.

| Outcome                                                                                                                                           | Process status                                                             | `end:` behaviour                                                                     |
| ------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------- | ------------------------------------------------------------------------------------ |
| EOF or pokie `exit`                                                                                                                               | 0                                                                          | Run once if initialization succeeded                                                 |
| Usage, `-F` usage error, operands to an inputless program, parsing, regex compilation, lowering, Python compilation, or static validation failure | 2                                                                          | Do not run                                                                           |
| Missing or unreadable input operand when reached                                                                                                  | 1                                                                          | Do not run                                                                           |
| Initialization (including invalid `FS`), input, guard, adapter, action, or suppression failure                                                    | 1                                                                          | Do not run                                                                           |
| Failure in `end:`                                                                                                                                 | 1                                                                          | Do not retry                                                                         |
| `SystemExit(n)` (`sys.exit(n)`)                                                                                                                   | `n`                                                                        | Not run before `end:`; inside `end:`, stop after any output and report `n` (FINAL-4) |
| `KeyboardInterrupt` or uncaught signal                                                                                                            | Host semantics (POSIX `SIGINT` shell status 130)                           | Not run before `end:`; inside `end:`, stop after any output (FINAL-4)                |
| Broken output pipe                                                                                                                                | POSIX `SIGPIPE` termination; exact shell status decided by 2.2.2 and 2.2.3 | Stop silently; `end:` does not finish                                                |

Table 2: Ratified command-line outcomes.

Pokie `exit` initially has no status argument; `exit STATUS` is a deferred
candidate in design §11. `SystemExit` and `KeyboardInterrupt` retain host
Python/process semantics and do not promise `end:` execution (FINAL-4):
`sys.exit(n)` from a rule ends with status `n` without `end:`, and as the last
statement of `end:` reports a status after the summary. This distinction avoids
treating `end:` as a general cleanup facility; Python context managers provide
user-owned resource cleanup, driver-owned operands close under INPUT-9, and no
hook spans the lifecycle (FINAL-5).

A failure diagnostic is written after flushing standard output and names the
pokie span and section, the operand and line for record-phase failures, `NR`,
and that `end:` was not run (FINAL-2). Broken output pipes use the default POSIX
`SIGPIPE` disposition: the process ends silently without a secondary traceback
and without finishing `end:` (FINAL-6). Control-signal suppression is detected
at runtime by the pending-signal flag and becomes an action failure
(CONTROL-3). Input failure after earlier output keeps the earlier output;
records before a decode error are delivered first (INPUT-3; INPUT-4).

## 5. Compiler pipeline

The pipeline separates language recognition from Python execution.

```mermaid
flowchart TD
    A[Pokie source and source spans] --> B[Lexer and parser]
    B --> C[Pokie IR and Python fragments]
    C --> D[Validation and binding analysis]
    D --> E[Python AST lowering and source map]
    E --> F[CPython compile]
    F --> G[Persistent program namespace]
    H[Sequential record reader] --> G
    I[Frozen adapter registry] --> D
    I --> G
    G --> J[User output or source diagnostics]
```

Figure 1: Proposed compiler and runtime boundaries.

The record reader delivers values to compiled code; input text never becomes
source. The registry participates in both static pattern resolution and runtime
attempts. The compiler does not create a Python frame for each rule.

## 6. Ratified semantic decisions

The table below is the rendered decision index for the
[contract register](../tests/contract_ratification/register.toml). It is kept
synchronized with the register by `test_contract_index_matches_register`; the
[decision register](decision-register.md) records the ownership and evidence
tasks, and
[ADR 0002](adrs/adr-0002-preserve-one-program-scope-and-ordered-lifecycle.md)
and [ADR 0005](adrs/adr-0005-give-the-record-reader-sole-ownership-of-input.md)
record the accepted scope, lifecycle, and input-ownership decisions.

<!-- ratified-contracts:start -->

| Decision    | Area               | Disposition | Owner verdict | Decided on |
| ----------- | ------------------ | ----------- | ------------- | ---------- |
| `SCOPE-1`   | scope              | amended     | accepted      | 2026-12-11 |
| `SCOPE-2`   | scope              | amended     | accepted      | 2026-12-11 |
| `SCOPE-3`   | scope              | ratified    | accepted      | 2026-12-11 |
| `SCOPE-4`   | scope              | amended     | accepted      | 2026-12-11 |
| `SCOPE-5`   | scope              | amended     | accepted      | 2026-12-11 |
| `SCOPE-6`   | scope              | ratified    | accepted      | 2026-12-11 |
| `SCOPE-7`   | scope              | amended     | accepted      | 2026-12-11 |
| `INPUT-1`   | input-ownership    | ratified    | accepted      | 2026-12-11 |
| `INPUT-2`   | input-ownership    | amended     | accepted      | 2026-12-11 |
| `INPUT-3`   | input-ownership    | amended     | accepted      | 2026-12-11 |
| `INPUT-4`   | input-ownership    | ratified    | accepted      | 2026-12-11 |
| `INPUT-5`   | input-ownership    | amended     | accepted      | 2026-12-11 |
| `INPUT-6`   | input-ownership    | amended     | accepted      | 2026-12-11 |
| `INPUT-7`   | input-ownership    | amended     | accepted      | 2026-12-11 |
| `INPUT-8`   | input-ownership    | ratified    | accepted      | 2026-12-11 |
| `INPUT-9`   | input-ownership    | ratified    | accepted      | 2026-12-11 |
| `INPUT-10`  | input-ownership    | amended     | accepted      | 2026-12-11 |
| `CONTROL-1` | control-transfer   | amended     | accepted      | 2026-12-11 |
| `CONTROL-2` | control-transfer   | ratified    | accepted      | 2026-12-11 |
| `CONTROL-3` | control-transfer   | amended     | accepted      | 2026-12-11 |
| `CONTROL-4` | control-transfer   | ratified    | accepted      | 2026-12-11 |
| `CONTROL-5` | control-transfer   | ratified    | accepted      | 2026-12-11 |
| `CONTROL-6` | control-transfer   | amended     | accepted      | 2026-12-11 |
| `BIND-1`    | binding-visibility | ratified    | accepted      | 2026-12-11 |
| `BIND-2`    | binding-visibility | ratified    | accepted      | 2026-12-11 |
| `BIND-3`    | binding-visibility | ratified    | accepted      | 2026-12-11 |
| `BIND-4`    | binding-visibility | amended     | accepted      | 2026-12-11 |
| `BIND-5`    | binding-visibility | amended     | accepted      | 2026-12-11 |
| `BIND-6`    | binding-visibility | ratified    | accepted      | 2026-12-11 |
| `BIND-7`    | binding-visibility | ratified    | accepted      | 2026-12-11 |
| `FINAL-1`   | finalization       | ratified    | accepted      | 2026-12-11 |
| `FINAL-2`   | finalization       | amended     | accepted      | 2026-12-11 |
| `FINAL-3`   | finalization       | ratified    | accepted      | 2026-12-11 |
| `FINAL-4`   | finalization       | ratified    | accepted      | 2026-12-11 |
| `FINAL-5`   | finalization       | ratified    | accepted      | 2026-12-11 |
| `FINAL-6`   | finalization       | amended     | accepted      | 2026-12-11 |
| `LEX-1`     | lexical            | deferred    | n/a           | -          |

<!-- ratified-contracts:end -->

Table 3: Ratified semantic decisions and owner verdicts.

## 7. Representative job corpus

The representative job corpus under `tests/job_corpus/jobs/` is the evidence
contract for later roadmap tasks. Each job's `job.toml` uses schema version 1
and records its inputs, expected standard output, exit status, failure
category, alternatives, and observations. The reference oracle and executable
alternatives must reproduce the specified outcomes or declare an inherent
divergence.
[ADR 0004](adrs/adr-0004-define-the-job-corpus-schema-and-reference-oracle.md)
defines the schema, reference-oracle role, and schema-versioning rule; the
[corpus document](job-corpus.md) lists the jobs and Phase 1 findings.
